import type { Metadata } from "next";

import { RegisterForm } from "@/features/auth/RegisterForm";

export const metadata: Metadata = {
  title: "Crear cuenta",
  description: "Crea tu cuenta de Oraculum.",
};

export default function RegisterPage() {
  return <RegisterForm />;
}
