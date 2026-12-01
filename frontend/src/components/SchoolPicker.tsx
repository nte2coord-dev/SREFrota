import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { School } from "lucide-react";
import { apiGet } from "@/lib/api";
import type { Escola } from "@/lib/types";
import { Input } from "@/components/ui/input";

const norm = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function escolaEndereco(e: Escola) {
  return [`${e.endereco}${e.numero ? `, ${e.numero}` : ""}`, e.bairro, e.cep && `CEP ${e.cep}`].filter(Boolean).join(" - ");
}

/** Campo "Local do evento" com sugestões da lista oficial de escolas da SRE. */
export function SchoolPicker({ value, onChange, onPick, testId }: {
  value: string; onChange: (v: string) => void; onPick: (e: Escola) => void; testId: string;
}) {
  const escolas = useQuery({ queryKey: ["escolas"], queryFn: () => apiGet<Escola[]>("/escolas"), staleTime: Infinity });
  const [open, setOpen] = useState(false);
  const q = norm(value.trim());
  const matches = q.length >= 2
    ? (escolas.data ?? []).filter((e) => norm(`${e.nome} ${e.municipio} ${e.codigo}`).includes(q)).slice(0, 8)
    : [];

  return (
    <div className="relative">
      <Input required value={value} autoComplete="off" placeholder="Digite o nome da escola ou local"
        onChange={(e) => { onChange(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
        data-testid={testId} />
      {open && matches.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-72 w-[min(28rem,90vw)] overflow-auto rounded-lg border border-slate-200 bg-white p-1 shadow-lg"
          data-testid={`${testId}-suggestions`}>
          {matches.map((e) => (
            <li key={e.codigo}>
              <button type="button" onMouseDown={(ev) => ev.preventDefault()}
                onClick={() => { onPick(e); setOpen(false); }}
                className="flex w-full items-start gap-2 rounded-md px-2 py-2 text-left transition-colors duration-100 hover:bg-blue-50"
                data-testid={`${testId}-option-${e.codigo}`}>
                <School className="mt-0.5 size-4 shrink-0 text-[#2563EB]" />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-slate-900">{e.nome}</span>
                  <span className="block truncate text-xs text-slate-500">{e.municipio} · {escolaEndereco(e)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
