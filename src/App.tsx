import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import { StoreProvider } from "./hooks/useOfflineStore";
import { Shell } from "./components/layout/Shell";
import { Home } from "./components/home/Home";
import { PatientManager } from "./components/home/PatientCard";
import { Anemia } from "./components/anemia/Anemia";
import { Diabetes } from "./components/diabetes/Diabetes";
import { Breathing } from "./components/breathing/Breathing";
import { Passport } from "./components/passport/Passport";
import { PageTitle } from "./components/layout/UI";
import { VoucherVerify } from "./components/voucher/VoucherVerify";

// Recharts-heavy screen loads on demand (precached by the service worker for offline use).
const SupervisorDashboard = lazy(() =>
  import("./components/supervisor/SupervisorDashboard").then((m) => ({ default: m.SupervisorDashboard })),
);
export default function App() {
  return (
    <StoreProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Shell />}>
            <Route index element={<Home />} />
            <Route
              path="patients"
              element={
                <>
                  <PageTitle
                    title="মা ও শিশুর তালিকা"
                    english="Your families, connected."
                  />
                  <PatientManager />
                </>
              }
            />
            <Route path="screen/anemia" element={<Anemia />} />
            <Route path="screen/diabetes" element={<Diabetes />} />
            <Route path="screen/breathing" element={<Breathing />} />
            <Route path="passport" element={<Passport />} />
            <Route path="voucher/:code" element={<VoucherVerify />} />
            <Route
              path="supervisor"
              element={
                <Suspense fallback={<p className="loading">লোড হচ্ছে…</p>}>
                  <SupervisorDashboard />
                </Suspense>
              }
            />
            <Route
              path="*"
              element={
                <>
                  <PageTitle
                    title="এই পৃষ্ঠাটি পাওয়া যায়নি"
                    english="Page not found"
                  />
                  <Link to="/" className="button">
                    হোমে ফিরে যান
                  </Link>
                </>
              }
            />
          </Route>
        </Routes>
      </BrowserRouter>
    </StoreProvider>
  );
}
