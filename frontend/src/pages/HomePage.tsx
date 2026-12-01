import { Link } from "react-router-dom";
import { CarFront, ClipboardList, ShieldCheck, UsersRound } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { SiteHeader } from "@/components/SiteHeader";
import { cn } from "@/lib/utils";

const profiles = [
  {
    title: "Solicitante / Passageiro",
    description: "Solicite veículos, peça carona ou acompanhe o retorno pelo protocolo.",
    icon: UsersRound,
    to: "/sistema",
    testId: "home-user-profile",
  },
  {
    title: "Motorista",
    description: "Consulte suas viagens atribuídas, horários, destinos e guias.",
    icon: CarFront,
    to: "/motorista",
    testId: "home-driver-profile",
  },
  {
    title: "Área administrativa",
    description: "Gerencie solicitações, caronas, veículos, motoristas e diretorias.",
    icon: ShieldCheck,
    to: "/login",
    testId: "home-admin-profile",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100">
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
        <section className="text-center" data-testid="home-hero">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#2563EB]">Superintendência Regional de Ensino</p>
          <h1 className="mt-3 text-4xl font-semibold tracking-tight text-slate-950 sm:text-5xl">SRE Metropolitana A</h1>
          <p className="mx-auto mt-4 max-w-2xl text-base text-slate-600">
            Escolha como deseja entrar no sistema de saídas, caronas e gestão da frota.
          </p>
        </section>

        <section className="mt-10 grid gap-5 md:grid-cols-3" aria-label="Perfis de acesso" data-testid="home-profile-options">
          {profiles.map((profile) => {
            const Icon = profile.icon;
            return (
              <Link
                key={profile.to}
                to={profile.to}
                className={cn(
                  buttonVariants({ variant: "outline" }),
                  "group h-full min-h-64 w-full flex-col items-start justify-between whitespace-normal rounded-2xl border-slate-200 bg-white p-6 text-left shadow-sm transition-[transform,box-shadow,border-color] hover:-translate-y-1 hover:border-blue-300 hover:shadow-lg",
                )}
                data-testid={profile.testId}
              >
                <span className="grid size-12 place-items-center rounded-xl bg-blue-50 text-[#1E3A8A] transition-colors group-hover:bg-[#1E3A8A] group-hover:text-white">
                  <Icon className="size-6" />
                </span>
                <span className="mt-8 block min-w-0">
                  <span className="block text-xl font-semibold text-slate-950">{profile.title}</span>
                  <span className="mt-2 block text-sm leading-6 text-slate-600">{profile.description}</span>
                </span>
                <span className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-[#1E3A8A]">
                  Acessar <ClipboardList className="size-4" />
                </span>
              </Link>
            );
          })}
        </section>
      </main>
    </div>
  );
}
