import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Home } from "lucide-react";
import { apiGet } from "@/lib/api";
import { errMsg } from "@/lib/format";
import type { DriverGuide } from "@/lib/types";
import { buttonVariants } from "@/components/ui/button";
import { GuideSheet } from "@/pages/DriverGuide";

export default function PublicDriverGuidePage() {
  const { tripId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const email = searchParams.get("email") ?? "";
  const query = useQuery({
    queryKey: ["driver-public-guide", tripId, email],
    queryFn: () => apiGet<DriverGuide>(`/motoristas/guia/${encodeURIComponent(tripId)}?email=${encodeURIComponent(email)}`),
    enabled: !!tripId && !!email,
    retry: false,
  });

  const error = !email
    ? "Informe o e-mail cadastrado do motorista."
    : query.isError
      ? errMsg(query.error)
      : null;

  return (
    <div>
      <nav className="no-print mx-auto mb-4 flex max-w-[210mm] justify-start px-4">
        <Link to="/motorista" className={buttonVariants({ variant: "outline" })} data-testid="driver-guide-home-link">
          <Home className="size-4" /> Voltar ao perfil do motorista
        </Link>
      </nav>
      {query.data ? (
        query.data.trip.destinos.map((_, destinationIndex) => (
          <GuideSheet
            key={destinationIndex}
            g={query.data}
            loading={false}
            error={null}
            protocolo={query.data.trip.protocolo}
            destinoIndex={destinationIndex}
            showPrintButton={destinationIndex === 0}
          />
        ))
      ) : (
        <GuideSheet
          g={undefined}
          loading={query.isLoading && !!email}
          error={error}
          protocolo={tripId}
        />
      )}
    </div>
  );
}
