import type { Metadata } from "next";

import { LoginForm } from "@/features/auth/LoginForm";

export const metadata: Metadata = {
  title: "Iniciar sesión",
  description: "Accede a tu cuenta de Oraculum para consultar tus créditos y lecturas.",
};

export default function LoginPage() {
  return <LoginForm />;
}
