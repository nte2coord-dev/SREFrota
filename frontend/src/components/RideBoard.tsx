import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowRight, Check, Clock3, Info, MapPin, Route as RouteIcon, Send, UserRound, UsersRound, X, Car } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import type { Carona, CaronaIn, Diretoria, RideOffer } from "@/lib/types";
import { errMsg } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const MONTHS = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"];
const STORE = "sre-frota-rides";
const blank = { nome: "", celular: "", email: "", diretoria: "", setor: "", motivo: "" };

function weekday(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("pt-BR", { weekday: "long" });
}

function loadRequested(): string[] {
  try { return JSON.parse(localStorage.getItem(STORE) || "[]") as string[]; } catch { return []; }
}

export function RideBoard() {
  const qc = useQueryClient();
  const offers = useQuery({ queryKey: ["ride-offers"], queryFn: () => apiGet<RideOffer[]>("/caronas/disponiveis") });
  const diretorias = useQuery({ queryKey: ["diretorias"], queryFn: () => apiGet<Diretoria[]>("/diretorias") });
  const [selected, setSelected] = useState<string | null>(null);
  const [requested, setRequested] = useState<string[]>(loadRequested);
  const [form, setForm] = useState(blank);
  const [created, setCreated] = useState<Record<string, string>>({});

  const req = useMutation({
    mutationFn: (body: CaronaIn) => apiPost<Carona>("/caronas", body),
    onSuccess: (c) => {
      const next = [...requested, c.trip_id];
      setRequested(next);
      localStorage.setItem(STORE, JSON.stringify(next));
      setCreated((p) => ({ ...p, [c.trip_id]: c.protocolo }));
      setSelected(null);
      setForm(blank);
      qc.invalidateQueries({ queryKey: ["ride-offers"] });
      toast.success(c.status === "deferida"
        ? `Vaga reservada — protocolo ${c.protocolo}`
        : `Pedido de carona enviado para análise — protocolo ${c.protocolo}`);
    },
    onError: (e) => toast.error(errMsg(e)),
  });

  const list = offers.data ?? [];

  return (
    <section data-testid="ride-board">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-[0.16em] text-[#2563EB]">vagas abertas</span>
          <h2 className="mt-1 text-2xl font-semibold text-slate-900">Encontre uma carona</h2>
          <p className="text-sm text-slate-500">Veja as saídas já solicitadas e peça uma vaga diretamente na viagem.</p>
        </div>
        <div className="flex gap-4 pb-1 text-xs text-slate-500">
          <span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full bg-green-500" /> com vagas</span>
          <span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full bg-amber-500" /> aguardando alocação</span>
        </div>
      </div>

      {offers.isLoading && <p className="text-slate-500">Carregando viagens...</p>}
      {(offers.isError || (offers.data && list.length === 0)) && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center" data-testid="ride-board-empty">
          <Car className="mx-auto size-8 text-slate-400" />
          <p className="mt-3 font-medium text-slate-700">Nenhuma viagem aberta no momento</p>
          <p className="text-sm text-slate-500">Assim que novas saídas forem solicitadas, elas aparecerão aqui.</p>
        </div>
      )}

      <div className="grid gap-3">
        {!offers.isError && list.map((o, idx) => {
          const unassigned = o.status !== "deferida" || o.vagas_disponiveis === null;
          const available = o.vagas_disponiveis ?? 0;
          const full = !unassigned && available <= 0;
          const isRequested = requested.includes(o.trip_id);
          const [, m, d] = o.data_saida.split("-");
          const destino = o.destinos[0];
          return (
            <article key={o.trip_id} style={{ animationDelay: `${idx * 50}ms` }}
              className="rise-in relative overflow-hidden rounded-xl border border-slate-200 bg-white transition-[box-shadow,transform] duration-200 hover:-translate-y-px hover:shadow-[0_8px_22px_rgba(20,52,58,0.06)]"
              data-testid={`ride-card-${o.protocolo}`}>
              <div className={`absolute inset-y-0 left-0 w-1 ${unassigned ? "bg-amber-500" : "bg-[#1E3A8A]"}`} />
              <div className="grid items-center gap-5 py-5 pl-7 pr-6 md:grid-cols-[96px_1fr_150px]">
                <div className="border-slate-200 text-center md:border-r md:pr-5">
                  <strong className="block text-4xl font-semibold leading-none tracking-tight text-[#1E3A8A]">{d}</strong>
                  <span className="text-[11px] font-extrabold text-[#1E3A8A]">{m} {MONTHS[Number(m) - 1]}</span>
                  <small className="mt-2 block text-[10px] capitalize text-slate-500">{weekday(o.data_saida)}</small>
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">{o.protocolo}</span>
                    <span className="text-xs text-slate-500">{o.diretoria}</span>
                  </div>
                  <h3 className="mt-2 truncate text-base font-semibold tracking-tight text-slate-900">
                    {o.destinos.map((x) => x.local).join(" → ")}
                  </h3>
                  <p className="flex items-center gap-1 truncate text-xs text-slate-500">
                    <MapPin className="size-3.5 shrink-0" /> {destino?.municipio}<span className="text-slate-300">·</span>{o.objetivo}
                  </p>
                  <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
                    <span className="flex items-center gap-1"><Clock3 className="size-3.5" /><strong className="text-sm text-slate-900">{o.hora_saida}</strong> saída</span>
                    <ArrowRight className="size-3.5" />
                    <span><strong className="text-sm text-slate-900">{o.hora_retorno}</strong> retorno</span>
                  </div>
                </div>
                <div className="grid grid-cols-[34px_1fr] items-center gap-x-2 border-slate-200 md:border-l md:pl-5">
                  <div className={`row-span-2 flex flex-col items-center ${unassigned ? "text-amber-600" : full ? "text-red-600" : "text-green-600"}`}>
                    <UsersRound className="size-4" />
                    <strong className="text-3xl leading-none tracking-tight" data-testid={`ride-card-vagas-${o.protocolo}`}>{unassigned ? "—" : available}</strong>
                  </div>
                  <span className="text-xs leading-tight text-slate-800">vagas<br />disponíveis</span>
                  <small className="text-[10px] text-slate-500">{unassigned ? "aguardando veículo" : `${o.vagas_ocupadas}/${o.vagas_totais} ocupadas`}</small>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-slate-100 py-3 pl-7 pr-6 text-xs text-slate-500">
                <span className="flex items-center gap-1.5" data-testid={`ride-card-solicitante-${o.protocolo}`}><UserRound className="size-3.5" /> Solicitante: {o.solicitante_nome}</span>
                <span className="flex items-center gap-1.5"><RouteIcon className="size-3.5" /> {o.roteiro}</span>
                <span className={`flex items-center gap-1.5 md:ml-auto ${unassigned ? "text-amber-700" : ""}`}>
                  <span className={`inline-block size-1.5 rounded-full ${unassigned ? "bg-amber-500" : "bg-green-500"}`} />
                  {o.veiculo ?? "Aguardando alocação"}
                </span>
                <button
                  disabled={full || isRequested}
                  onClick={() => { setSelected(o.trip_id); setForm(blank); }}
                  data-testid={`ride-request-btn-${o.protocolo}`}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-2 text-xs font-extrabold transition-[background-color,color] duration-150 disabled:cursor-not-allowed ${
                    isRequested ? "bg-green-50 text-green-700" : full ? "bg-slate-100 text-slate-400" : "bg-blue-50 text-[#1E3A8A] hover:bg-blue-100"}`}>
                  {isRequested ? <><Check className="size-4" /> Pedido enviado{created[o.trip_id] ? ` · ${created[o.trip_id]}` : ""}</>
                    : full ? "Sem vagas" : <>Pedir carona <ArrowRight className="size-4" /></>}
                </button>
              </div>

              {selected === o.trip_id && (
                <form
                  className="relative grid gap-2 border-t border-blue-100 bg-blue-50/50 py-4 pl-7 pr-10 md:grid-cols-2 lg:grid-cols-3 md:items-end"
                  data-testid={`ride-request-form-${o.protocolo}`}
                  onSubmit={(e) => { e.preventDefault(); req.mutate({ trip_id: o.trip_id, ...form }); }}
                >
                  <div className="md:col-span-full">
                    <strong className="block text-sm text-slate-900">Peça sua vaga em {destino?.local}</strong>
                    <span className="text-xs text-slate-500">Sem observações, a vaga é reservada automaticamente quando houver lugar disponível. Com observações, a administração avaliará o pedido.</span>
                  </div>
                  <Input required minLength={2} placeholder="Seu nome" aria-label="Seu nome" value={form.nome}
                    onChange={(e) => setForm({ ...form, nome: e.target.value })} data-testid="ride-nome-input" />
                  <Input required minLength={8} placeholder="Celular" aria-label="Celular" value={form.celular}
                    onChange={(e) => setForm({ ...form, celular: e.target.value })} data-testid="ride-celular-input" />
                  <Input required type="email" placeholder="E-mail" aria-label="E-mail" value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })} data-testid="ride-email-input" />
                  <Input required minLength={2} placeholder="Setor do solicitante" aria-label="Setor do solicitante" value={form.setor}
                    onChange={(e) => setForm({ ...form, setor: e.target.value })} data-testid="ride-setor-input" />
                  <Select value={form.diretoria} onValueChange={(v: string) => setForm({ ...form, diretoria: v })}>
                    <SelectTrigger className="w-full bg-white" data-testid="ride-diretoria-select">
                      <SelectValue>{(v) => (v as string) || <span className="text-slate-400">Diretoria</span>}</SelectValue>
                    </SelectTrigger>
                    <SelectContent>
                      {(diretorias.data ?? []).map((dd) => (
                        <SelectItem key={dd.id} value={dd.nome} data-testid={`ride-diretoria-option-${dd.id}`}>{dd.nome}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Button type="submit" size="sm" disabled={req.isPending} data-testid="ride-submit-btn">
                    <Send className="size-4" /> {req.isPending ? "Enviando..." : "Enviar pedido"}
                  </Button>
                  <Input className="md:col-span-full" placeholder="Observações (opcional)" aria-label="Observações" value={form.motivo}
                    onChange={(e) => setForm({ ...form, motivo: e.target.value })} data-testid="ride-motivo-input" />
                  <button type="button" onClick={() => setSelected(null)} aria-label="Fechar pedido de carona"
                    className="absolute right-2 top-2 text-slate-400 hover:text-slate-700" data-testid="ride-close-btn">
                    <X className="size-4" />
                  </button>
                </form>
              )}
            </article>
          );
        })}
      </div>

      <div className="mt-5 flex items-center gap-3 rounded-lg bg-slate-100/80 px-4 py-3 text-xs leading-relaxed text-slate-600">
        <Info className="size-4 shrink-0 text-[#1E3A8A]" />
        <p><strong className="text-slate-900">Como funciona?</strong> Sem observações, a vaga é reservada automaticamente quando houver lugar disponível. Pedidos com observações aguardam análise da administração.
          A lotação é atualizada a cada confirmação. Cancelamentos são aceitos até as 16h do dia anterior à saída, em “Acompanhar pedido”.</p>
      </div>
    </section>
  );
}
