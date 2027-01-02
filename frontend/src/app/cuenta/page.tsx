import type { Metadata } from "next";

import { AccountView } from "@/features/auth/AccountView";

export const metadata: Metadata = {
  title: "Mi cuenta",
  description: "Consulta tu identidad y tus créditos disponibles en Oraculum.",
};

export default function AccountPage() {
  return <AccountView />;
}
