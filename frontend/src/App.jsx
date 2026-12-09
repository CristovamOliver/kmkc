import { BrowserRouter } from "react-router-dom";
import { PageProgressOverlay } from "./components/ui/PageProgressOverlay";
import { ReportJobsToast } from "./components/ui/ReportJobsToast";
import { AppRoutes } from "./routes/AppRoutes";
import { AuthProvider } from "./store/AuthContext";
import { ReportJobsProvider } from "./store/ReportJobsContext";
import { ThemeProvider } from "./store/ThemeContext";

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <ReportJobsProvider>
            <PageProgressOverlay />
            <AppRoutes />
            <ReportJobsToast />
          </ReportJobsProvider>
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
