import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col items-center justify-center px-6 py-20 text-center">
      <p className="font-display text-7xl font-semibold text-bronze/70 sm:text-8xl">404</p>
      <p className="mt-5 text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-bronze">
        El sendero se pierde en la niebla
      </p>
      <h1 className="mt-4 font-display text-3xl font-semibold text-parchment sm:text-4xl">
        Esta página no está en el mapa.
      </h1>
      <p className="mt-4 max-w-md text-sm leading-6 text-mist">
        Puede que el ritual haya cambiado de lugar o que nunca haya existido. Vuelve al inicio
        para elegir uno de los tres modos.
      </p>
      <Link href="/" className="button-primary mt-8">
        Volver al inicio
      </Link>
    </main>
  );
}
