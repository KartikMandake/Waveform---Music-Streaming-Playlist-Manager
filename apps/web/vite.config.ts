import path from "path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [react(), {
		name: "release-version",
		generateBundle() {
			this.emitFile({ type: "asset", fileName: "version.json", source: JSON.stringify({ release: process.env.RENDER_GIT_COMMIT || process.env.GITHUB_SHA || "development" }) });
		},
	}],
	resolve: {
		alias: {
			"@": path.resolve(__dirname, "./src"),
		},
	},
	server: {
		port: 5173,
		strictPort: true,
		proxy: {
			"/api": process.env.WAVEFORM_DEV_API_TARGET || "http://127.0.0.1:4173",
		},
	},
});
