import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { Esqueleto } from "./app/Esqueleto";

// Punto de entrada. Las rutas, los proveedores y la sesión se agregan en la fase fundacional (T054).
const raiz = document.getElementById("raiz");
if (raiz === null) {
  throw new Error("No se encontró el elemento raíz de la aplicación.");
}

createRoot(raiz).render(
  <StrictMode>
    <Esqueleto />
  </StrictMode>,
);
