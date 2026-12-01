import { Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import PublicPortal from "@/pages/PublicPortal";
import AdminLogin from "@/pages/AdminLogin";
import AdminDashboard from "@/pages/AdminDashboard";
import DriverGuidePage from "@/pages/DriverGuide";
import NteGuidePage from "@/pages/NteGuide";
import HomePage from "@/pages/HomePage";
import DriverPortal from "@/pages/DriverPortal";
import PublicDriverGuidePage from "@/pages/PublicDriverGuide";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/sistema" element={<PublicPortal />} />
        <Route path="/motorista" element={<DriverPortal />} />
        <Route path="/motorista/guia/:tripId" element={<PublicDriverGuidePage />} />
        <Route path="/login" element={<AdminLogin />} />
        <Route path="/admin" element={<AdminDashboard />} />
        <Route path="/guia/:tripId" element={<DriverGuidePage />} />
        <Route path="/guia-setor/:protocolo" element={<NteGuidePage />} />
        <Route path="/guia-nte/:protocolo" element={<NteGuidePage />} />
        <Route path="*" element={<HomePage />} />
      </Routes>
      <Toaster richColors />
    </>
  );
}
