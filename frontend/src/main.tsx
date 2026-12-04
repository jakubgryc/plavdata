import { ColorSchemeScript, MantineProvider } from "@mantine/core";
import { DatesProvider } from "@mantine/dates";
import { Notifications } from "@mantine/notifications";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Navigate, type Params, useLocation, useParams } from "react-router";
import { RouterProvider } from "react-router/dom";
import "dayjs/locale/cs";
import "@mantine/core/styles.css";
import "@mantine/notifications/styles.css";
import "@mantine/dates/styles.css";
import "mantine-datatable/styles.css";
import "./index.css";
import App from "./App.tsx";
import RequireAdmin from "./components/shared/RequireAdmin.tsx";
import AdminControlCenterPage from "./pages/admin/controlCenter.tsx";
import { AdminGroupsPage } from "./pages/admin/groups";
import { AdminSwimmersPage } from "./pages/admin/SwimmersAdmin.tsx";
import AttendancePage from "./pages/attendance";
import ClubRecords from "./pages/clubRecords";
import CompareSwimmers from "./pages/compareSwimmers";
import CompetitionDetail from "./pages/competitionDetail";
import Competitions from "./pages/competitions";
import Home from "./pages/home";
import Login from "./pages/login";
import NotFound from "./pages/notFound";
import PersonalBests from "./pages/personalBests";
import RegisterPage from "./pages/register";
import Results from "./pages/results";
import SwimmerProfile from "./pages/swimmerProfile";
import Utils from "./pages/utils";
import { theme } from "./theme";
import { authApi } from "./utils/auth";

function AdminEntry() {
  if (!authApi.isAuthenticated()) {
    return <Login />;
  }
  const role = authApi.getRole();
  if (role === "admin") {
    return <Navigate to="/admin/ovladaci-centrum" replace />;
  }
  return <Navigate to="/dochazka" replace />;
}

// Redirects an old URL to its Czech slug, keeping the :params and the query string/hash.
function LegacyRedirect({ to }: { to: string | ((params: Params) => string) }) {
  const params = useParams();
  const { search, hash } = useLocation();
  const pathname = typeof to === "function" ? to(params) : to;
  return <Navigate to={{ pathname, search, hash }} replace />;
}

const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      {
        index: true,
        element: <Home />,
      },
      {
        path: "porovnani-plavcu",
        element: <CompareSwimmers />,
      },
      {
        path: "compare-swimmers",
        element: <LegacyRedirect to="/porovnani-plavcu" />,
      },
      {
        path: "osobni-rekordy",
        element: <PersonalBests />,
      },
      {
        path: "personal-bests",
        element: <LegacyRedirect to="/osobni-rekordy" />,
      },
      {
        path: "klubove-rekordy",
        element: <ClubRecords />,
      },
      {
        path: "club-records",
        element: <LegacyRedirect to="/klubove-rekordy" />,
      },
      {
        path: "nastroje",
        element: <Utils />,
      },
      {
        path: "utils",
        element: <LegacyRedirect to="/nastroje" />,
      },
      {
        path: "plavec/:id",
        element: <SwimmerProfile />,
      },
      {
        path: "swimmer/:id",
        element: <LegacyRedirect to={({ id }) => `/plavec/${id}`} />,
      },
      {
        path: "zavody",
        element: <Competitions />,
      },
      {
        path: "competitions",
        element: <LegacyRedirect to="/zavody" />,
      },
      {
        path: "zavody/:id",
        element: <CompetitionDetail />,
      },
      {
        path: "competitions/:id",
        element: <LegacyRedirect to={({ id }) => `/zavody/${id}`} />,
      },
      {
        path: "dochazka",
        element: <AttendancePage />,
      },
      {
        path: "attendance",
        element: <LegacyRedirect to="/dochazka" />,
      },
      {
        path: "admin",
        element: <AdminEntry />,
      },
      {
        path: "registrace",
        element: <RegisterPage />,
      },
      {
        path: "register",
        element: <LegacyRedirect to="/registrace" />,
      },
      {
        path: "admin/plavci",
        element: (
          <RequireAdmin>
            <AdminSwimmersPage />
          </RequireAdmin>
        ),
      },
      {
        path: "admin/swimmers",
        element: <LegacyRedirect to="/admin/plavci" />,
      },
      {
        path: "admin/skupiny",
        element: (
          <RequireAdmin>
            <AdminGroupsPage />
          </RequireAdmin>
        ),
      },
      {
        path: "admin/groups",
        element: <LegacyRedirect to="/admin/skupiny" />,
      },
      {
        path: "admin/ovladaci-centrum",
        element: (
          <RequireAdmin>
            <AdminControlCenterPage />
          </RequireAdmin>
        ),
      },
      {
        path: "admin/control-center",
        element: <LegacyRedirect to="/admin/ovladaci-centrum" />,
      },
      {
        path: "vysledky",
        element: <Results />,
      },
      {
        path: "results",
        element: <LegacyRedirect to="/vysledky" />,
      },
      {
        path: "*",
        element: <NotFound />,
      },
    ],
  },
]);
const root = document.getElementById("root");

if (!root) {
  throw new Error("Root element not found");
}

createRoot(root).render(
  <StrictMode>
    <DatesProvider settings={{ locale: "cs" }}>
      <ColorSchemeScript defaultColorScheme="dark" />
      <MantineProvider theme={theme} defaultColorScheme="dark">
        <Notifications position="top-right" zIndex={1000} />
        <RouterProvider router={router} />
      </MantineProvider>
    </DatesProvider>
  </StrictMode>,
);
