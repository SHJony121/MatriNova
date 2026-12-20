import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { LanguageProvider } from "./hooks/useLanguage";
import { SessionProvider, useSession } from "./hooks/useSession";
import { StoreProvider } from "./hooks/useOfflineStore";
import { Shell } from "./components/layout/Shell";
import { PageTitle } from "./components/layout/UI";
import { Login, Splash } from "./components/account/Login";
import { Account, PasswordForm } from "./components/account/Account";
import { Home } from "./components/home/Home";
import { PatientManager } from "./components/home/PatientCard";
import { Anemia } from "./components/anemia/Anemia";
import { LabHome, LabShell } from "./components/voucher/LabHome";
import { VoucherVerify } from "./components/voucher/VoucherVerify";
import { AdminShell } from "./components/admin/AdminShell";
import { Overview } from "./components/admin/Overview";
import { People } from "./components/admin/People";
import { SignIns } from "./components/admin/SignIns";
import { Families } from "./components/admin/Families";
import { Activity } from "./components/admin/Activity";
import { System } from "./components/admin/System";

// Keep the initial home screen light. All route chunks are precached for offline use.
const Passport = lazy(() => import("./components/passport/Passport").then((m) => ({ default: m.Passport })));
const AudioGuide = lazy(() => import("./components/guide/AudioGuide").then((m) => ({ default: m.AudioGuide })));
const Diabetes = lazy(() => import("./components/diabetes/Diabetes").then((m) => ({ default: m.Diabetes })));
const Breathing = lazy(() => import("./components/breathing/Breathing").then((m) => ({ default: m.Breathing })));
const Programme = lazy(() =>
  import("./components/admin/Programme").then((m) => ({ default: m.Programme })),
);

const page = (element: ReactNode) => (
  <Suspense fallback={<p className="loading">লোড হচ্ছে…</p>}>{element}</Suspense>
);

export default function App() {
  return (
    <LanguageProvider>
      <SessionProvider>
        <BrowserRouter>
          <Gate />
        </BrowserRouter>
      </SessionProvider>
    </LanguageProvider>
  );
}

/** Nothing of the app is shown before sign-in, and each role has its own set of pages. */
function Gate() {
  const { user, checking } = useSession();
  if (checking) return <Splash />;
  if (!user) return <Login />;
  if (user.mustChangePassword) return <PasswordForm first />;
  if (user.role === "admin") return <AdminRoutes />;
  if (user.role === "lab") return <LabRoutes />;
  return (
    <StoreProvider key={user.id}>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Home />} />
          {user.role === "health_worker" && (
            <>
              <Route
                path="patients"
                element={
                  <>
                    <PageTitle title="রোগীর তালিকা" english="Patients" />
                    <PatientManager />
                  </>
                }
              />
              <Route path="voucher/:code" element={<VoucherVerify />} />
            </>
          )}
          <Route path="screen/anemia" element={<Anemia />} />
          <Route path="screen/diabetes" element={page(<Diabetes />)} />
          <Route path="screen/breathing" element={page(<Breathing />)} />
          <Route path="passport" element={page(<Passport />)} />
          <Route path="guide" element={page(<AudioGuide />)} />
          <Route path="account" element={<Account />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </StoreProvider>
  );
}

function LabRoutes() {
  return (
    <Routes>
      <Route element={<LabShell />}>
        <Route index element={<LabHome />} />
        <Route path="voucher/:code" element={<VoucherVerify />} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

function AdminRoutes() {
  return (
    <Routes>
      <Route element={<AdminShell />}>
        <Route index element={<Overview />} />
        <Route path="people" element={<People />} />
        <Route path="sign-ins" element={<SignIns />} />
        <Route path="families" element={<Families />} />
        <Route path="programme" element={page(<Programme />)} />
        <Route path="activity" element={<Activity />} />
        <Route path="system" element={<System />} />
        <Route path="supervisor" element={<Navigate to="/programme" replace />} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

function NotFound() {
  return (
    <>
      <PageTitle title="এই পৃষ্ঠাটি পাওয়া যায়নি" english="Page not found" />
      <Link to="/" className="button">
        হোমে ফিরে যান · Home
      </Link>
    </>
  );
}
