import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-6 sm:py-8">
      <Link
        href="/"
        className="group inline-flex items-center gap-3 rounded-full py-1 pr-2 text-parchment/90 transition-colors duration-300 hover:text-parchment"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 32 32"
          className="size-7 text-bronze transition-transform duration-500 ease-out group-hover:rotate-45"
          fill="none"
        >
          <path d="M16 2 30 16 16 30 2 16Z" stroke="currentColor" strokeWidth="1.2" />
          <path d="M16 8.5 23.5 16 16 23.5 8.5 16Z" stroke="currentColor" strokeWidth="1" opacity="0.7" />
          <circle cx="16" cy="16" r="2" fill="currentColor" />
        </svg>
        <span className="font-display text-sm font-semibold tracking-[0.34em]">ORACULUM</span>
      </Link>

      <Link
        href="/#modos"
        className="hidden rounded-full border border-white/10 px-4 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.2em] text-mist transition-colors duration-300 hover:border-bronze/50 hover:text-parchment sm:inline-flex"
      >
        Los tres modos
      </Link>
    </header>
  );
}
