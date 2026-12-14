import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import ListenerApp from "./listener/ListenerApp";
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './listener/api';

createRoot(document.getElementById("root")!).render(
	<StrictMode>
		<QueryClientProvider client={queryClient}><ListenerApp /></QueryClientProvider>
	</StrictMode>
);
