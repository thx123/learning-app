import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  // public/python/ is a copy. It is checked where its source lives.
  globalIgnores([".next/**", "next-env.d.ts", "public/python/**", "worker/**", "api/**", "src/lib/api-types.ts", "test-results/**"]),
]);
