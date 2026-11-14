"use client";

import { createContext, type FormEvent, type ReactNode, useContext, useState } from "react";
import { Activity, ArrowRight, LockKeyhole } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";

const Session = createContext({ key: "", signOut: () => {} });
export const useSession = () => useContext(Session);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = String(new FormData(event.currentTarget).get("key")).trim();
    setBusy(true);
    setError("");
    try {
      await api("/integrations/status", input);
      setKey(input);
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  if (!key) return (
    <main className="login">
      <div className="login-feature">
        <div className="brand"><span className="brand-icon"><Activity size={23} /></span> MedGuard AI</div>
        <div><p className="eyebrow">FIAP · TECH CHALLENGE FASE 4</p>
          <h1>Monitoramento<br />clínico multimodal</h1>
          <p>Pacientes, sinais vitais e eventos reunidos em uma plataforma demonstrativa.</p>
        </div>
        <span className="login-foot">MEDGUARD AI <span> / </span> AMBIENTE ACADÊMICO</span>
      </div>
      <div className="login-panel">
        <form onSubmit={signIn}>
          <span className="login-lock"><LockKeyhole size={24} /></span>
          <h2>Acesso ao painel</h2>
          <p>Use a chave de operador definida em <code>DEMO_OPERATORS</code>.</p>
          <label htmlFor="operator-key">Chave de acesso</label>
          <input id="operator-key" name="key" type="password" required autoComplete="off" />
          {error && <p role="alert" className="error">{error}</p>}
          <Button disabled={busy}>{busy ? "Verificando…" : "Entrar no painel"}<ArrowRight size={17} /></Button>
          <small>Ambiente demonstrativo · Use apenas dados sintéticos.</small>
        </form>
      </div>
    </main>
  );
  return <Session.Provider value={{ key, signOut: () => setKey("") }}>{children}</Session.Provider>;
}
