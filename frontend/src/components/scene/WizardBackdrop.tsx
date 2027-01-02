/**
 * Escenario global, puramente CSS en esta primera base.
 *
 * Capas futuras (siempre dentro de este contenedor `fixed inset-0 z-0`):
 * 1. Imagen/vídeo del hechicero optimizado (AVIF/WebP, vídeo opcional sin audio).
 * 2. Viñeta y humo.
 * 3. Canvas 2D de brasas, pausado fuera de vista y desactivado con movimiento reducido.
 */
export function WizardBackdrop() {
  return (
    <div aria-hidden="true" className="wizard-backdrop pointer-events-none fixed inset-0 z-0 overflow-hidden">
      <div className="wizard-backdrop__aurora" />
      <div className="wizard-backdrop__fog" />
      <div className="wizard-backdrop__stars" />
      <div className="wizard-backdrop__vignette" />
    </div>
  );
}
