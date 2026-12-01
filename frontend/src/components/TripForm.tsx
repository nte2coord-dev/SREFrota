import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, MapPin, Plus, Siren, Trash2, CalendarClock, FileText } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import type { Destino, Diretoria, Roteiro, ServidorAcompanhante, Tipo, Trip, TripIn } from "@/lib/types";
import { errMsg, fmtDate } from "@/lib/format";
import { sectorGuideType } from "@/lib/sector";
import { cn } from "@/lib/utils";
import { Button, buttonVariants } from "@/components/ui/button";
import { SchoolPicker, escolaEndereco } from "@/components/SchoolPicker";
import { BrazilianDateInput, BrazilianTimeInput } from "@/components/BrazilianDateTimeInputs";
import { EducationEmailInput } from "@/components/EducationEmailInput";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const emptyDestino = (): Destino => ({ municipio: "", local: "", endereco: "", email: "" });
const emptyServidor = (): ServidorAcompanhante => ({ nome: "", celular: "", email: "", setor: "" });

const initial = (): TripIn => ({
  solicitante_nome: "",
  solicitante_email: "",
  solicitante_celular: "",
  setor: "",
  ramal: "",
  diretoria: "",
  tipo: "Rotina",
  data_servico: "",
  data_saida: "",
  hora_saida: "",
  hora_retorno: "",
  roteiro: "Ida e volta",
  motorista_aguarda: false,
  motorista_necessario: true,
  condutor_nome: "",
  servidor_local_embarque: "",
  passageiros: 1,
  servidores: [],
  destinos: [emptyDestino()],
  objetivo: "",
});

function Segmented<T extends string>({
  value, options, onChange, testId,
}: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; testId: string }) {
  return (
    <div className="flex flex-wrap gap-2" role="radiogroup" data-testid={testId}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          data-testid={`${testId}-${o.value.toLowerCase().replace(/\s+/g, "-")}`}
          onClick={() => onChange(o.value)}
          className={cn(
            "rounded-lg border px-4 py-2 text-sm font-medium transition-[background-color,border-color,color,transform] duration-150 active:scale-[0.98]",
            value === o.value
              ? o.value === "Emergencial"
                ? "border-red-600 bg-red-600 text-white"
                : "border-[#1E3A8A] bg-[#1E3A8A] text-white"
              : "border-slate-300 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Field({ label, hint, required, children, htmlFor }: {
  label: string; hint?: string; required?: boolean; children: React.ReactNode; htmlFor?: string;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={htmlFor} className="text-sm font-medium text-slate-800">
        {label} {required && <span className="text-red-600">*</span>}
      </Label>
      {children}
      {hint && <p className="text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

function SectionTitle({ n, title, sub }: { n: string; title: string; sub?: string }) {
  return (
    <div className="mb-5 flex items-baseline gap-3 border-b border-slate-200 pb-3">
      <span className="font-mono text-xs text-[#2563EB]">{n}</span>
      <div>
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        {sub && <p className="text-sm text-slate-500">{sub}</p>}
      </div>
    </div>
  );
}

export function TripForm() {
  const qc = useQueryClient();
  const [f, setF] = useState<TripIn>(initial);
  const [done, setDone] = useState<Trip | null>(null);
  const diretorias = useQuery({ queryKey: ["diretorias"], queryFn: () => apiGet<Diretoria[]>("/diretorias") });

  const set = <K extends keyof TripIn>(k: K, v: TripIn[K]) => setF((p) => ({ ...p, [k]: v }));
  const setDest = (i: number, k: keyof Destino, v: string) =>
    setF((p) => ({ ...p, destinos: p.destinos.map((d, j) => (j === i ? { ...d, [k]: v } : d)) }));
  const setServidor = (i: number, k: keyof ServidorAcompanhante, v: string) =>
    setF((p) => ({ ...p, servidores: p.servidores.map((s, j) => (j === i ? { ...s, [k]: v } : s)) }));
  const setPassageiros = (passageiros: number) => setF((p) => ({
    ...p,
    passageiros,
    servidores: Array.from(
      { length: passageiros - 1 },
      (_, index) => p.servidores[index] ?? emptyServidor(),
    ),
  }));

  const fillTestData = () => {
    const pick = <T,>(items: T[]) => items[Math.floor(Math.random() * items.length)];
    const futureDate = new Date();
    futureDate.setDate(futureDate.getDate() + 7 + Math.floor(Math.random() * 24));
    const isoDate = [
      futureDate.getFullYear(),
      String(futureDate.getMonth() + 1).padStart(2, "0"),
      String(futureDate.getDate()).padStart(2, "0"),
    ].join("-");
    const firstNames = ["Ana", "Bruno", "Carla", "Daniel", "Elisa", "Felipe"];
    const lastNames = ["Almeida", "Barbosa", "Costa", "Ferreira", "Gomes", "Lima"];
    const name = `${pick(firstNames)} ${pick(lastNames)}`;
    const phone = `(${31 + Math.floor(Math.random() * 10)}) 9${String(Math.floor(Math.random() * 100000000)).padStart(8, "0")}`;
    const passageiros = Math.floor(Math.random() * 4) + 1;
    const motoristaNecessario = Math.random() < 0.5;
    const testDestination = pick([
      { municipio: "Belo Horizonte", local: "Escola Estadual de Teste Alfa", endereco: "Rua de Teste, 100" },
      { municipio: "Contagem", local: "Escola Estadual de Teste Beta", endereco: "Avenida de Teste, 200" },
      { municipio: "Betim", local: "Escola Estadual de Teste Gama", endereco: "Praça de Teste, 300" },
    ]);

    setF({
      solicitante_nome: name,
      solicitante_email: `${name.toLowerCase().replace(" ", ".")}${Math.floor(Math.random() * 9000 + 1000)}@educacao.mg.gov.br`,
      solicitante_celular: phone,
      setor: pick(["Setor de Teste", "NTE", "Prestação de Contas"]),
      ramal: String(Math.floor(Math.random() * 9000 + 1000)),
      diretoria: pick(diretorias.data?.map((d) => d.nome) ?? ["Diretoria de Teste"]),
      tipo: pick<Tipo>(["Rotina", "Emergencial"]),
      data_servico: isoDate,
      data_saida: isoDate,
      hora_saida: "08:00",
      hora_retorno: "17:00",
      roteiro: "Ida e volta",
      motorista_aguarda: Math.random() < 0.5,
      motorista_necessario: motoristaNecessario,
      condutor_nome: motoristaNecessario ? "" : `${pick(firstNames)} ${pick(lastNames)}`,
      servidor_local_embarque: "Servidor de teste — recepção da SRE",
      passageiros,
      servidores: Array.from({ length: passageiros - 1 }, (_, index) => ({
        nome: `${pick(firstNames)} ${pick(lastNames)}`,
        celular: `(${31 + Math.floor(Math.random() * 10)}) 9${String(Math.floor(Math.random() * 100000000)).padStart(8, "0")}`,
        email: `servidor.teste${index + 1}.${Math.floor(Math.random() * 900 + 100)}@educacao.mg.gov.br`,
        setor: pick(["Setor de Teste", "NTE", "Prestação de Contas"]),
      })),
      destinos: [{
        ...testDestination,
        email: `escola.teste${Math.floor(Math.random() * 900 + 100)}@educacao.mg.gov.br`,
      }],
      objetivo: pick([
        "Realizar visita técnica para acompanhamento das atividades escolares.",
        "Acompanhar e orientar a equipe escolar.",
        "Realizar reunião de trabalho com a direção da escola.",
      ]),
    });
    toast.success("Dados de teste preenchidos. Revise antes de enviar.");
  };

  const create = useMutation({
    mutationFn: (body: TripIn) => apiPost<Trip>("/trips", body),
    onSuccess: (t) => {
      setDone(t);
      setF(initial());
      qc.invalidateQueries({ queryKey: ["track"] });
      toast.success(`Solicitação registrada — protocolo ${t.protocolo}`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    onError: (e) => toast.error(errMsg(e)),
  });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!f.diretoria) return toast.error("Selecione a diretoria");
    create.mutate(f);
  };

  if (done) {
    return (
      <div className="rise-in rounded-2xl border border-green-200 bg-white p-8 shadow-sm" data-testid="trip-success-panel">
        <CheckCircle2 className="size-10 text-green-600" />
        <h3 className="mt-4 text-2xl font-semibold text-slate-900">Solicitação enviada</h3>
        <p className="mt-1 text-slate-600">Guarde o número de protocolo para acompanhar seu pedido. Você também receberá o retorno por e-mail.</p>
        <div className="mt-6 inline-flex items-center gap-3 rounded-xl bg-slate-900 px-5 py-3 text-white">
          <span className="text-xs uppercase tracking-widest text-slate-400">Protocolo</span>
          <span className="font-mono text-xl" data-testid="trip-success-protocol">{done.protocolo}</span>
        </div>
        <p className="mt-4 text-sm text-slate-600">
          Saída em {fmtDate(done.data_saida)} às {done.hora_saida} · Status: <b>aguardando análise</b>
        </p>
        {sectorGuideType(done.setor) && (
          <div className="mt-5 rounded-xl border border-blue-100 bg-blue-50/60 p-4" data-testid={sectorGuideType(done.setor) === "nte" ? "trip-success-nte" : "trip-success-pcontas"}>
            <p className="text-sm text-slate-700"><b>{sectorGuideType(done.setor) === "nte" ? "Setor NTE:" : sectorGuideType(done.setor) === "pcontas" ? "Prestação de Contas:" : `${done.setor}:`}</b> a guia de visita foi gerada e enviada para {done.solicitante_email}.</p>
            <a href={`/guia-setor/${done.protocolo}?email=${encodeURIComponent(done.solicitante_email)}`} target="_blank" rel="noreferrer"
              className={cn(buttonVariants({ size: "sm" }), "mt-3")} data-testid={sectorGuideType(done.setor) === "nte" ? "trip-success-nte-guide-link" : "trip-success-pcontas-guide-link"}>
              <FileText className="size-4" /> Abrir guia de visita
            </a>
          </div>
        )}
        <Button className="mt-6" variant="outline" onClick={() => setDone(null)} data-testid="trip-new-request-btn">
          Fazer nova solicitação
        </Button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-6" data-testid="trip-form">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-blue-300 bg-blue-50/60 p-4">
        <p className="text-sm text-slate-700">Preencha o formulário automaticamente com dados fictícios para teste.</p>
        <Button type="button" variant="outline" onClick={fillTestData} data-testid="trip-fill-test-data">
          Preencher dados de teste
        </Button>
      </div>
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <SectionTitle n="01" title="Solicitante" sub="Identificação de quem solicita a saída" />
        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Nome do solicitante" required htmlFor="nome">
            <Input id="nome" required value={f.solicitante_nome} onChange={(e) => set("solicitante_nome", e.target.value)} data-testid="trip-nome-input" />
          </Field>
          <Field label="E-mail para retorno" required htmlFor="email" hint="Você receberá o deferimento/indeferimento neste e-mail.">
            <EducationEmailInput id="email" required value={f.solicitante_email} onChange={(v) => set("solicitante_email", v)} data-testid="trip-email-input" />
          </Field>
          <Field label="Diretoria" required>
            <Select value={f.diretoria} onValueChange={(v: string) => set("diretoria", v)}>
              <SelectTrigger className="w-full" data-testid="trip-diretoria-select">
                <SelectValue>{(v) => (v as string) || <span className="text-slate-400">Selecione a diretoria</span>}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {(diretorias.data ?? []).map((d) => (
                  <SelectItem key={d.id} value={d.nome} data-testid={`trip-diretoria-option-${d.id}`}>{d.nome}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label="Setor" required htmlFor="setor">
            <Input id="setor" required value={f.setor} onChange={(e) => set("setor", e.target.value)} data-testid="trip-setor-input" />
          </Field>
          <Field label="Celular" required htmlFor="cel" hint="Com DDD. Ex.: (31) 99999-0000">
            <Input id="cel" type="tel" required minLength={8} value={f.solicitante_celular} onChange={(e) => set("solicitante_celular", e.target.value)} data-testid="trip-celular-input" />
          </Field>
          <Field label="Ramal" htmlFor="ramal">
            <Input id="ramal" value={f.ramal} onChange={(e) => set("ramal", e.target.value)} data-testid="trip-ramal-input" />
          </Field>
          <Field label="Nº de passageiros (incluindo você)" required htmlFor="pax" hint="O veículo tem 5 lugares no total, incluindo o motorista: informe até 4 passageiros.">
            <Input id="pax" type="number" min={1} max={4} required value={f.passageiros}
              onChange={(e) => setPassageiros(Math.min(4, Math.max(1, Number(e.target.value) || 1)))} data-testid="trip-passageiros-input" />
          </Field>
          {f.servidores.length > 0 && (
            <div className="space-y-4 md:col-span-2" data-testid="trip-accompanying-servers">
              <p className="text-sm text-slate-600">Informe os dados dos {f.servidores.length} servidor(es) acompanhante(s), além do solicitante principal.</p>
              {f.servidores.map((servidor, index) => (
                <fieldset key={index} className="rounded-xl border border-slate-200 bg-slate-50 p-4" data-testid={`trip-servidor-${index + 1}`}>
                  <legend className="px-1 text-sm font-semibold text-slate-800">Servidor acompanhante {index + 1}</legend>
                  <div className="grid gap-4 md:grid-cols-2">
                    <Field label="Nome" required htmlFor={`servidor-${index + 1}-nome`}>
                      <Input id={`servidor-${index + 1}-nome`} required minLength={2} value={servidor.nome}
                        onChange={(e) => setServidor(index, "nome", e.target.value)} data-testid={`trip-servidor-${index + 1}-nome`} />
                    </Field>
                    <Field label="Celular" required htmlFor={`servidor-${index + 1}-celular`}>
                      <Input id={`servidor-${index + 1}-celular`} required minLength={8} type="tel" value={servidor.celular}
                        onChange={(e) => setServidor(index, "celular", e.target.value)} data-testid={`trip-servidor-${index + 1}-celular`} />
                    </Field>
                    <Field label="E-mail" required htmlFor={`servidor-${index + 1}-email`}>
                      <EducationEmailInput id={`servidor-${index + 1}-email`} required value={servidor.email}
                        onChange={(v) => setServidor(index, "email", v)} data-testid={`trip-servidor-${index + 1}-email`} />
                    </Field>
                    <Field label="Setor" required htmlFor={`servidor-${index + 1}-setor`}>
                      <Input id={`servidor-${index + 1}-setor`} required minLength={2} value={servidor.setor}
                        onChange={(e) => setServidor(index, "setor", e.target.value)} data-testid={`trip-servidor-${index + 1}-setor`} />
                    </Field>
                  </div>
                </fieldset>
              ))}
            </div>
          )}
          <div className="md:col-span-2">
            <Field label="É necessário motorista?" required>
              <Segmented<"Sim" | "Não">
                testId="trip-motorista-necessario"
                value={f.motorista_necessario ? "Sim" : "Não"}
                onChange={(value) => setF((p) => ({
                  ...p,
                  motorista_necessario: value === "Sim",
                  condutor_nome: value === "Sim" ? "" : p.condutor_nome,
                }))}
                options={[{ value: "Sim", label: "Sim" }, { value: "Não", label: "Não" }]}
              />
            </Field>
          </div>
          {!f.motorista_necessario && (
            <div className="md:col-span-2">
              <Field
                label={'Caso a resposta acima seja "Não", informe o nome do condutor'}
                required
                htmlFor="condutor-nome"
                hint="Informe o nome completo do credenciado que irá conduzir o veículo."
              >
                <Input
                  id="condutor-nome"
                  required
                  maxLength={150}
                  value={f.condutor_nome}
                  onChange={(e) => set("condutor_nome", e.target.value)}
                  data-testid="trip-condutor-nome-input"
                />
              </Field>
            </div>
          )}
          <div className="md:col-span-2">
            <Field
              label="Caso algum servidor não vá sair da SRE, indique o nome do servidor e o local onde o motorista deverá encontrá-lo:"
              htmlFor="servidor-local-embarque"
            >
              <Textarea
                id="servidor-local-embarque"
                rows={2}
                maxLength={500}
                value={f.servidor_local_embarque}
                onChange={(e) => set("servidor_local_embarque", e.target.value)}
                data-testid="trip-servidor-local-embarque-input"
              />
            </Field>
          </div>
          <div className="md:col-span-2">
            <Field label="Tipo de solicitação" required>
              <Segmented<Tipo> testId="trip-tipo" value={f.tipo} onChange={(v) => set("tipo", v)}
                options={[{ value: "Rotina", label: "Rotina" }, { value: "Emergencial", label: "Emergencial" }]} />
            </Field>
            {f.tipo === "Emergencial" && (
              <p className="mt-2 flex items-center gap-2 text-sm text-red-700"><Siren className="size-4" /> Solicitações emergenciais têm prioridade na análise.</p>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <SectionTitle n="02" title="Serviço externo" sub="Datas, horários e roteiro" />
        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Data do serviço externo" required htmlFor="dserv">
            <BrazilianDateInput id="dserv" required value={f.data_servico} onChange={(v) => set("data_servico", v)} data-testid="trip-data-servico-input" />
          </Field>
          <Field label="Data de saída da SRE" required htmlFor="dsaida">
            <BrazilianDateInput id="dsaida" required value={f.data_saida} onChange={(v) => set("data_saida", v)} data-testid="trip-data-saida-input" />
          </Field>
          <Field label="Hora de saída da SRE" required htmlFor="hsaida" hint="Hora prevista para saída da SRE.">
            <BrazilianTimeInput id="hsaida" required value={f.hora_saida} onChange={(v) => set("hora_saida", v)} data-testid="trip-hora-saida-input" />
          </Field>
          <Field label="Hora de retorno à SRE" required htmlFor="hret" hint="Hora prevista de chegada na SRE.">
            <BrazilianTimeInput id="hret" required value={f.hora_retorno} onChange={(v) => set("hora_retorno", v)} data-testid="trip-hora-retorno-input" />
          </Field>
          <Field label="Roteiro" required>
            <Segmented<Roteiro> testId="trip-roteiro" value={f.roteiro} onChange={(v) => set("roteiro", v)}
              options={[{ value: "Ida e volta", label: "Ida e volta" }, { value: "Somente ida", label: "Somente ida" }, { value: "Somente volta", label: "Somente volta" }]} />
          </Field>
          <Field label="Há necessidade que o motorista aguarde no local?" required>
            <Segmented<"sim" | "nao"> testId="trip-aguarda" value={f.motorista_aguarda ? "sim" : "nao"}
              onChange={(v) => set("motorista_aguarda", v === "sim")}
              options={[{ value: "sim", label: "Sim" }, { value: "nao", label: "Não" }]} />
          </Field>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <SectionTitle n="03" title="Destinos" sub="Até 10 locais. O destino 01 é obrigatório." />
        <div className="space-y-5">
          {f.destinos.map((d, i) => {
            const n = String(i + 1).padStart(2, "0");
            const req = i === 0;
            return (
              <div key={i} className="rise-in relative rounded-xl border border-slate-200 bg-slate-50/60 p-4" data-testid={`trip-destino-${n}`}>
                <div className="mb-3 flex items-center justify-between">
                  <span className="flex items-center gap-2 text-sm font-semibold text-slate-800"><MapPin className="size-4 text-[#2563EB]" /> Destino {n}</span>
                  {!req && (
                    <Button type="button" variant="ghost" size="sm" data-testid={`trip-destino-${n}-remove-btn`}
                      onClick={() => setF((p) => ({ ...p, destinos: p.destinos.filter((_, j) => j !== i) }))}>
                      <Trash2 className="size-4" /> Remover
                    </Button>
                  )}
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <Field label={`${n} - Local do evento`} required hint="Digite o nome da escola para preencher o endereço, ou informe CAMG / outro órgão.">
                    <SchoolPicker value={d.local} onChange={(v) => setDest(i, "local", v)} testId={`trip-destino-${n}-local-input`}
                      onPick={(e) => setF((p) => ({ ...p, destinos: p.destinos.map((x, j) => (j === i ? { municipio: e.municipio, local: e.nome, endereco: escolaEndereco(e), email: e.email } : x)) }))} />
                  </Field>
                  <Field label={`${n} - Endereço do local`} required hint="Favor verificar o endereço completo antes de fazer a solicitação.">
                    <Input required value={d.endereco} onChange={(e) => setDest(i, "endereco", e.target.value)} data-testid={`trip-destino-${n}-endereco-input`} />
                  </Field>
                  <Field label={`${n} - Município`} required>
                    <Input required value={d.municipio} onChange={(e) => setDest(i, "municipio", e.target.value)} data-testid={`trip-destino-${n}-municipio-input`} />
                  </Field>
                  <Field label={`${n} - E-mail da escola`}>
                    <EducationEmailInput value={d.email ?? ""} onChange={(v) => setDest(i, "email", v)} data-testid={`trip-destino-${n}-email-input`} />
                  </Field>
                </div>
              </div>
            );
          })}
          {f.destinos.length < 10 && (
            <Button type="button" variant="outline" data-testid="trip-add-destino-btn"
              onClick={() => setF((p) => ({ ...p, destinos: [...p.destinos, emptyDestino()] }))}>
              <Plus className="size-4" /> Adicionar destino {String(f.destinos.length + 1).padStart(2, "0")}
            </Button>
          )}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <SectionTitle n="04" title="Objetivo" />
        <Field label="Objetivo" required htmlFor="obj" hint="Informe o motivo da ida ao local. Ex.: Reunião de acompanhamento do PIP.">
          <Textarea id="obj" required rows={4} value={f.objetivo} onChange={(e) => set("objetivo", e.target.value)} data-testid="trip-objetivo-input" />
        </Field>
      </section>

      <div className="flex items-center justify-between gap-4 rounded-2xl bg-slate-900 p-5 text-white">
        <p className="flex items-center gap-2 text-sm text-slate-300"><CalendarClock className="size-4 text-sky-400" /> Após o envio, a administração analisará e você receberá o retorno.</p>
        <Button type="submit" size="lg" disabled={create.isPending} data-testid="submit-trip-btn"
          className="bg-sky-400 text-slate-900 hover:bg-sky-300">
          {create.isPending ? "Enviando..." : "Enviar solicitação"}
        </Button>
      </div>
    </form>
  );
}
