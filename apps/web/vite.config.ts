import { defineConfig } from "vite";

export default defineConfig({
  // Relative asset URLs keep the portal deployable at the GitHub Pages project path.
  base: "./",
  build: {
    rollupOptions: {
      input: {
        main: "index.html",
        flasher: "flasher.html",
      },
    },
  },
});
