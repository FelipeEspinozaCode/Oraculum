from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from infrastructure.db.models.billing_model import (
    CreditLedgerEntryModel,
    CreditReservationModel,
    CreditWalletModel,
)
from services.billing.exceptions import (
    IdempotencyConflict,
    InsufficientCredits,
    InvalidBillingInput,
    InvalidReservationState,
    ReservationNotFound,
)
from services.billing.validation import validate_amount, validate_idempotency_key


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CreditLedgerService:
    """Libro de créditos con reservas atómicas e idempotencia en base de datos.

    El saldo disponible vive en ``credit_wallets`` y se modifica con UPDATE
    condicionales (``balance >= amount``) para evitar carreras entre workers.
    Cada movimiento queda auditado en ``credit_ledger_entries`` con una clave
    de idempotencia única.
    """

    def __init__(self, db: Session):
        self.db = db

    def get_balance(self, user_id: str) -> int:
        balance = self.db.scalar(
            select(CreditWalletModel.balance).where(
                CreditWalletModel.user_id == user_id
            )
        )
        return int(balance or 0)

    def _find_entry(self, idempotency_key: str) -> CreditLedgerEntryModel | None:
        return self.db.scalar(
            select(CreditLedgerEntryModel).where(
                CreditLedgerEntryModel.idempotency_key == idempotency_key
            )
        )

    def _existing_grant(
        self, idempotency_key: str, user_id: str, amount: int
    ) -> CreditLedgerEntryModel | None:
        entry = self._find_entry(idempotency_key)
        if entry is None:
            return None
        if (
            entry.user_id != user_id
            or entry.entry_type != "grant"
            or entry.amount != amount
        ):
            raise IdempotencyConflict(
                "La clave de idempotencia ya se usó con otros parámetros."
            )
        return entry

    def _grant_in_transaction(
        self, user_id: str, amount: int, idempotency_key: str
    ) -> CreditLedgerEntryModel:
        key = validate_idempotency_key(idempotency_key)
        credits = validate_amount(amount)

        existing = self._existing_grant(key, user_id, credits)
        if existing is not None:
            return existing

        wallet = self.db.get(CreditWalletModel, user_id)
        if wallet is None:
            self.db.add(CreditWalletModel(user_id=user_id, balance=0))
            self.db.flush()

        now = _utcnow()
        result = self.db.execute(
            update(CreditWalletModel)
            .where(CreditWalletModel.user_id == user_id)
            .values(
                balance=CreditWalletModel.balance + credits,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise InvalidBillingInput("No se pudo actualizar el saldo del usuario.")

        balance_after = self.get_balance(user_id)
        entry = CreditLedgerEntryModel(
            user_id=user_id,
            entry_type="grant",
            amount=credits,
            balance_after=balance_after,
            idempotency_key=key,
            created_at=now,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def grant_credits(
        self, user_id: str, amount: int, idempotency_key: str
    ) -> CreditLedgerEntryModel:
        """Acredita créditos (solo webhook verificado o herramienta admin)."""
        key = validate_idempotency_key(idempotency_key)
        credits = validate_amount(amount)
        try:
            entry = self._grant_in_transaction(user_id, credits, key)
            self.db.commit()
            self.db.refresh(entry)
            return entry
        except IntegrityError as exc:
            self.db.rollback()
            existing = self._existing_grant(key, user_id, credits)
            if existing is not None:
                return existing
            raise IdempotencyConflict(
                "No se pudo aplicar la operación idempotente."
            ) from exc
        except IdempotencyConflict:
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def reserve_credits(
        self, user_id: str, amount: int, idempotency_key: str
    ) -> CreditReservationModel:
        """Reserva créditos de forma atómica o devuelve la reserva ya creada."""
        key = validate_idempotency_key(idempotency_key)
        credits = validate_amount(amount)

        existing = self.db.scalar(
            select(CreditReservationModel).where(
                CreditReservationModel.idempotency_key == key
            )
        )
        if existing is not None:
            if existing.user_id != user_id or existing.amount != credits:
                raise IdempotencyConflict(
                    "La clave de idempotencia ya se usó con otros parámetros."
                )
            return existing

        reservation_id = str(uuid.uuid4())
        now = _utcnow()
        try:
            result = self.db.execute(
                update(CreditWalletModel)
                .where(
                    CreditWalletModel.user_id == user_id,
                    CreditWalletModel.balance >= credits,
                )
                .values(
                    balance=CreditWalletModel.balance - credits,
                    updated_at=now,
                )
            )
            if result.rowcount != 1:
                self.db.rollback()
                existing = self.db.scalar(
                    select(CreditReservationModel).where(
                        CreditReservationModel.idempotency_key == key
                    )
                )
                if existing is not None:
                    if existing.user_id != user_id or existing.amount != credits:
                        raise IdempotencyConflict(
                            "La clave de idempotencia ya se usó con otros parámetros."
                        )
                    return existing
                raise InsufficientCredits("Créditos insuficientes.")

            balance_after = self.get_balance(user_id)
            reservation = CreditReservationModel(
                id=reservation_id,
                user_id=user_id,
                amount=credits,
                status="reserved",
                idempotency_key=key,
                created_at=now,
                updated_at=now,
            )
            self.db.add(reservation)
            self.db.flush()

            self.db.add(
                CreditLedgerEntryModel(
                    user_id=user_id,
                    entry_type="reserve",
                    amount=-credits,
                    balance_after=balance_after,
                    idempotency_key=f"reserve:{reservation_id}",
                    reservation_id=reservation_id,
                    created_at=now,
                )
            )
            self.db.flush()
            self.db.commit()
            self.db.refresh(reservation)
            return reservation
        except IntegrityError as exc:
            self.db.rollback()
            existing = self.db.scalar(
                select(CreditReservationModel).where(
                    CreditReservationModel.idempotency_key == key
                )
            )
            if existing is not None:
                if existing.user_id != user_id or existing.amount != credits:
                    raise IdempotencyConflict(
                        "La clave de idempotencia ya se usó con otros parámetros."
                    )
                return existing
            raise IdempotencyConflict(
                "No se pudo crear una reserva única."
            ) from exc
        except (InsufficientCredits, IdempotencyConflict):
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def settle_reservation(self, reservation_id: str) -> CreditReservationModel:
        reservation = self.db.get(CreditReservationModel, reservation_id)
        if reservation is None:
            raise ReservationNotFound("Reserva no encontrada.")
        if reservation.status == "settled":
            return reservation
        if reservation.status != "reserved":
            raise InvalidReservationState("La reserva ya fue liberada.")

        now = _utcnow()
        ledger_key = f"settle:{reservation_id}"
        try:
            result = self.db.execute(
                update(CreditReservationModel)
                .where(
                    CreditReservationModel.id == reservation_id,
                    CreditReservationModel.status == "reserved",
                )
                .values(status="settled", updated_at=now)
            )
            if result.rowcount != 1:
                self.db.rollback()
                fresh = self.db.get(CreditReservationModel, reservation_id)
                if fresh is not None and fresh.status == "settled":
                    return fresh
                raise InvalidReservationState("La reserva ya no está activa.")

            balance_after = self.get_balance(reservation.user_id)
            if self._find_entry(ledger_key) is None:
                self.db.add(
                    CreditLedgerEntryModel(
                        user_id=reservation.user_id,
                        entry_type="settle",
                        amount=0,
                        balance_after=balance_after,
                        idempotency_key=ledger_key,
                        reservation_id=reservation_id,
                        created_at=now,
                    )
                )
            self.db.commit()
            self.db.refresh(reservation)
            return reservation
        except IntegrityError:
            self.db.rollback()
            fresh = self.db.get(CreditReservationModel, reservation_id)
            if fresh is not None and fresh.status == "settled":
                return fresh
            raise
        except Exception:
            self.db.rollback()
            raise

    def release_reservation(self, reservation_id: str) -> CreditReservationModel:
        reservation = self.db.get(CreditReservationModel, reservation_id)
        if reservation is None:
            raise ReservationNotFound("Reserva no encontrada.")
        if reservation.status == "released":
            return reservation
        if reservation.status != "reserved":
            raise InvalidReservationState("La reserva ya fue liquidada.")

        now = _utcnow()
        ledger_key = f"release:{reservation_id}"
        try:
            result = self.db.execute(
                update(CreditReservationModel)
                .where(
                    CreditReservationModel.id == reservation_id,
                    CreditReservationModel.status == "reserved",
                )
                .values(status="released", updated_at=now)
            )
            if result.rowcount != 1:
                self.db.rollback()
                fresh = self.db.get(CreditReservationModel, reservation_id)
                if fresh is not None and fresh.status == "released":
                    return fresh
                raise InvalidReservationState("La reserva ya no está activa.")

            result = self.db.execute(
                update(CreditWalletModel)
                .where(CreditWalletModel.user_id == reservation.user_id)
                .values(
                    balance=CreditWalletModel.balance + reservation.amount,
                    updated_at=now,
                )
            )
            if result.rowcount != 1:
                raise InvalidBillingInput("No se pudo devolver el saldo reservado.")

            balance_after = self.get_balance(reservation.user_id)
            if self._find_entry(ledger_key) is None:
                self.db.add(
                    CreditLedgerEntryModel(
                        user_id=reservation.user_id,
                        entry_type="release",
                        amount=reservation.amount,
                        balance_after=balance_after,
                        idempotency_key=ledger_key,
                        reservation_id=reservation_id,
                        created_at=now,
                    )
                )
            self.db.commit()
            self.db.refresh(reservation)
            return reservation
        except IntegrityError:
            self.db.rollback()
            fresh = self.db.get(CreditReservationModel, reservation_id)
            if fresh is not None and fresh.status == "released":
                return fresh
            raise
        except Exception:
            self.db.rollback()
            raise
