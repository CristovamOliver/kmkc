import { BrowserRouter } from "react-router-dom";
import { PageProgressOverlay } from "./components/ui/PageProgressOverlay";
import { AppRoutes } from "./routes/AppRoutes";
import { AuthProvider } from "./store/AuthContext";
import { ThemeProvider } from "./store/ThemeContext";

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <PageProgressOverlay />
          <AppRoutes />
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
