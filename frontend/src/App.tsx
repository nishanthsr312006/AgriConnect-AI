import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AiAssistantDrawer } from "./components/AiAssistantDrawer";
import { Navbar } from "./components/Navbar";
import { ToastStack } from "./components/ToastStack";
import { AppProvider } from "./context/AppContext";
import { AdminDashboard } from "./pages/AdminDashboard";
import { AuthPage } from "./pages/AuthPage";
import { BuyerTerminal } from "./pages/BuyerTerminal";
import { EquipmentStore } from "./pages/EquipmentStore";
import { FarmerHub } from "./pages/FarmerHub";
import { LandingMarketplace } from "./pages/LandingMarketplace";
import { MarketIntelligence } from "./pages/MarketIntelligence";

export function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
          <Navbar />
          <ToastStack />
          <main>
            <Routes>
              <Route path="/" element={<LandingMarketplace />} />
              <Route path="/auth" element={<AuthPage />} />
              <Route path="/farmer" element={<FarmerHub />} />
              <Route path="/buyer" element={<BuyerTerminal />} />
              <Route path="/equipment" element={<EquipmentStore />} />
              <Route path="/intelligence" element={<MarketIntelligence />} />
              <Route path="/admin" element={<AdminDashboard />} />
            </Routes>
          </main>
          <AiAssistantDrawer />
        </div>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;
