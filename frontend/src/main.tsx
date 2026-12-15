import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router";

import { Proveedores } from "./app/proveedores";
import { rutas } from "./app/rutas";
import "./compartido/estilos.css";

const raiz = document.getElementById("raiz");
if (raiz === null) {
  throw new Error("No se encontró el elemento raíz de la aplicación.");
}

const enrutador = createBrowserRouter(rutas);

createRoot(raiz).render(
  <StrictMode>
    <Proveedores>
      <RouterProvider router={enrutador} />
    </Proveedores>
  </StrictMode>,
);
