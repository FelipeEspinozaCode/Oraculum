import { ModeCard } from "@/features/readings/ModeCard";
import { READING_MODES } from "@/features/readings/modes";

export default function HomePage() {
  return (
    <main className="mx-auto w-full max-w-6xl px-6 pb-12 pt-8 sm:pt-14">
      <section className="relative mx-auto max-w-3xl text-center">
        <p className="animate-rise-in text-[0.68rem] font-semibold uppercase tracking-[0.32em] text-bronze">
          Tarot · Runas · Carta astral
        </p>
        <h1 className="animate-rise-in animate-rise-in--1 mt-6 font-display text-[2.65rem] font-semibold leading-[1.08] tracking-[-0.01em] text-parchment sm:text-6xl lg:text-7xl">
          Tu pregunta abre.
          <span className="mt-2 block bg-gradient-to-r from-[#e8cfa4] via-[#b99968] to-[#8b6d45] bg-clip-text text-transparent">
            El oráculo responde.
          </span>
        </h1>
        <p className="animate-rise-in animate-rise-in--2 mx-auto mt-7 max-w-xl text-base leading-7 text-mist sm:text-lg sm:leading-8">
          Un espacio para detenerte, mirar el símbolo y escuchar lo que ya sabes. Elige el
          lenguaje con el que quieres preguntar.
        </p>
        <div className="animate-rise-in animate-rise-in--3 mt-9 flex justify-center">
          <a href="#modos" className="button-primary">
            Elegir una lectura
            <span aria-hidden="true">↓</span>
          </a>
        </div>
        <p className="animate-rise-in animate-rise-in--3 mt-5 text-xs text-mist/55">
          Las lecturas reales se abrirán de forma progresiva. Sin resultados inventados.
        </p>
      </section>

      <section id="modos" aria-labelledby="modos-title" className="mt-24 scroll-mt-24 sm:mt-32">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-bronze/80">
            Tres puertas
          </p>
          <h2
            id="modos-title"
            className="mt-3 font-display text-3xl font-semibold tracking-tight text-parchment sm:text-4xl"
          >
            Elige tu lenguaje
          </h2>
          <p className="mt-4 text-sm leading-6 text-mist sm:text-base">
            Cada modo tiene su propio ritual, su propio ritmo y su propia forma de mirar.
          </p>
        </div>

        <div className="mt-12 grid gap-5 md:grid-cols-3">
          {READING_MODES.map((mode, index) => (
            <ModeCard key={mode.id} mode={mode} index={index} />
          ))}
        </div>
      </section>

      <section className="mt-24 grid gap-10 border-t border-white/8 pt-12 sm:mt-32 sm:grid-cols-3">
        <div>
          <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-bronze/80">
            Símbolos antes que ruido
          </p>
          <p className="mt-3 text-sm leading-6 text-mist">
            Cada tirada empieza por un gesto pequeño. La interfaz se aparta para dejar que la
            lectura ocupe el centro.
          </p>
        </div>
        <div>
          <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-bronze/80">
            Una lectura cada vez
          </p>
          <p className="mt-3 text-sm leading-6 text-mist">
            Nada de resultados automáticos ni promesas vacías: solo se abrirá lo que el oráculo
            pueda sostener de verdad.
          </p>
        </div>
        <div>
          <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-bronze/80">
            Tus preguntas, tuyas
          </p>
          <p className="mt-3 text-sm leading-6 text-mist">
            El acceso, las lecturas y los créditos viven en un backend separado. El navegador
            solo muestra lo que la API confirma.
          </p>
        </div>
      </section>
    </main>
  );
}
