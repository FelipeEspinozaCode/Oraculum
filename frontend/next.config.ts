import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // El sitio se publica como artefacto estático en Netlify (out/).
  // No habilitar cacheComponents/partialPrefetching: no son compatibles con output: "export".
  output: "export",
  trailingSlash: true,
  poweredByHeader: false,
  images: {
    // La optimización de imágenes de Next requiere servidor; los assets se optimizan en el repo.
    unoptimized: true,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
