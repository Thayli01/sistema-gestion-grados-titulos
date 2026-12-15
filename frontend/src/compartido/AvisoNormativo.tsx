// Aviso de un aspecto normativo pendiente de validación (T055; Principio VIII): solo informa.

export function AvisosNormativos({ avisos }: { avisos: string[] }) {
  if (avisos.length === 0) return null;
  return (
    <section aria-labelledby="avisos-normativos" className="avisos">
      <h2 id="avisos-normativos">Aspectos normativos pendientes de validación</h2>
      <ul>
        {avisos.map((aviso) => (
          <li key={aviso}>{aviso}</li>
        ))}
      </ul>
    </section>
  );
}
