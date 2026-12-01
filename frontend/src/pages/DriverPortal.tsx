import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, CarFront, Clock3, MapPin, Printer, Route, UserRound } from "lucide-react";
import { toast } from "sonner";
import { apiGet } from "@/lib/api";
import { errMsg, fmtDate } from "@/lib/format";
import type { Driver, DriverTrip } from "@/lib/types";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { SiteHeader } from "@/components/SiteHeader";
import { StatusBadge } from "@/components/StatusBadge";

export default function DriverPortal() {
  const [email, setEmail] = useState(() => localStorage.getItem("sre_frota_driver_email") ?? "");
  const [driver, setDriver] = useState<Driver | null>(null);
  const [trips, setTrips] = useState<DriverTrip[]>([]);

  const load = useMutation({
    mutationFn: async () => {
      const cleanEmail = email.trim();
      const profile = await apiGet<Driver>(`/motoristas/perfil?email=${encodeURIComponent(cleanEmail)}`);
      const assignedTrips = await apiGet<DriverTrip[]>(`/motoristas/viagens?email=${encodeURIComponent(cleanEmail)}`);
      return { profile, assignedTrips, cleanEmail };
    },
    onSuccess: ({ profile, assignedTrips, cleanEmail }) => {
      localStorage.setItem("sre_frota_driver_email", cleanEmail);
      setDriver(profile);
      setTrips(assignedTrips);
      toast.success(`Perfil carregado para ${profile.nome}`);
    },
    onError: (error) => toast.error(errMsg(error, "Não foi possível localizar o motorista")),
  });

  const withdraw = () => {
    localStorage.removeItem("sre_frota_driver_email");
    setDriver(null);
    setTrips([]);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <SiteHeader
        right={
          <Link to="/" className={buttonVariants({ variant: "outline", size: "sm" })} data-testid="driver-profile-home-link">
            Página inicial
          </Link>
        }
      />
      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <span className="grid size-11 place-items-center rounded-xl bg-[#1E3A8A] text-white"><CarFront className="size-5" /></span>
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#2563EB]">Perfil do motorista</p>
              <h1 className="mt-1 text-2xl font-semibold text-slate-950">Minhas viagens e guias</h1>
            </div>
          </div>
          {!driver ? (
            <form
              className="mt-6 grid max-w-xl gap-3 sm:grid-cols-[1fr_auto] sm:items-end"
              onSubmit={(event) => { event.preventDefault(); load.mutate(); }}
              data-testid="driver-profile-form"
            >
              <div className="space-y-1.5">
                <Label htmlFor="driver-email">E-mail cadastrado</Label>
                <Input
                  id="driver-email"
                  type="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="nome@educacao.mg.gov.br"
                  data-testid="driver-profile-email"
                />
              </div>
              <Button type="submit" disabled={load.isPending} data-testid="driver-profile-load-btn">
                {load.isPending ? "Consultando..." : "Acessar perfil"}
              </Button>
            </form>
          ) : (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-blue-50 p-4">
              <div>
                <p className="font-semibold text-slate-950" data-testid="driver-profile-name">{driver.nome}</p>
                <p className="text-sm text-slate-600">{driver.email}</p>
              </div>
              <Button type="button" variant="outline" onClick={withdraw} data-testid="driver-profile-exit-btn">Sair do perfil</Button>
            </div>
          )}
        </section>

        {driver && (
          <section className="mt-6" data-testid="driver-profile-trips">
            <div className="mb-4 flex items-end justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#2563EB]">Escala atribuída</p>
                <h2 className="mt-1 text-xl font-semibold text-slate-950">{trips.length} viagem(ns)</h2>
              </div>
            </div>

            {trips.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-slate-600" data-testid="driver-profile-empty">
                Nenhuma viagem foi atribuída a este motorista.
              </div>
            ) : (
              <div className="grid gap-4">
                {trips.map((trip) => (
                  <article key={trip.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm" data-testid={`driver-trip-${trip.protocolo}`}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="font-mono text-xs text-slate-500">{trip.protocolo}</p>
                        <h3 className="mt-1 text-lg font-semibold text-slate-950">{trip.destinos.map((destination) => destination.local).join(" → ")}</h3>
                      </div>
                      <StatusBadge value={trip.status} />
                    </div>
                    <div className="mt-4 grid gap-3 text-sm text-slate-600 sm:grid-cols-2 lg:grid-cols-4">
                      <p className="flex items-center gap-2"><Clock3 className="size-4" /> {fmtDate(trip.data_saida)} · {trip.hora_saida} às {trip.hora_retorno}</p>
                      <p className="flex items-center gap-2"><UserRound className="size-4" /> {trip.solicitante_nome}</p>
                      <p className="flex items-center gap-2"><MapPin className="size-4" /> {trip.destinos[0]?.municipio}</p>
                      <p className="flex items-center gap-2"><Route className="size-4" /> {trip.passageiros} passageiro(s)</p>
                    </div>
                    {trip.vehicle && (
                      <p className="mt-3 text-sm text-slate-600">Veículo: <b>{trip.vehicle.modelo} — {trip.vehicle.placa}</b></p>
                    )}
                    {trip.status !== "cancelada" && (
                      <Link
                        to={`/motorista/guia/${trip.id}?email=${encodeURIComponent(driver.email)}`}
                        className={buttonVariants({ size: "sm", className: "mt-4" })}
                        data-testid={`driver-trip-guide-${trip.protocolo}`}
                      >
                        <Printer className="size-4" /> Abrir guia <ArrowRight className="size-4" />
                      </Link>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
