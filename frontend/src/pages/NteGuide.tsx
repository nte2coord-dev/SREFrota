import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Home } from "lucide-react";
import { apiGet } from "@/lib/api";
import type { DriverGuide } from "@/lib/types";
import { errMsg } from "@/lib/format";
import { GuideSheet } from "@/pages/DriverGuide";
import { buttonVariants } from "@/components/ui/button";
import { sectorGuideType } from "@/lib/sector";

export default function NteGuidePage() {
  const { protocolo = "" } = useParams();
  const [sp] = useSearchParams();
  const email = sp.get("email") ?? "";
  const q = useQuery({
    queryKey: ["guia-setor", protocolo, email],
    queryFn: () => apiGet<DriverGuide>(`/guia-setor/${encodeURIComponent(protocolo)}?email=${encodeURIComponent(email)}`),
    enabled: !!email,
    retry: false,
  });
  const guideType = q.data ? sectorGuideType(q.data.trip.setor) : null;
  const error = !email ? "Informe o e-mail do solicitante para abrir a guia." : q.isError ? errMsg(q.error) : null;
  return (
    <div>
      <nav className="no-print mx-auto mb-4 flex max-w-[210mm] justify-start px-4">
        <Link to="/" className={buttonVariants({ variant: "outline" })} data-testid="sector-guide-home-link">
          <Home className="size-4" /> Voltar à página inicial
        </Link>
      </nav>
      {!q.data ? (
        <GuideSheet
          nte={guideType === "nte"}
          pcontas={guideType === "pcontas"}
        specialGuide={!!guideType}
          loading={q.isLoading && !!email}
          error={error}
          protocolo={protocolo}
        />
      ) : (
        q.data.trip.destinos.map((_, destinoIndex) => (
          <GuideSheet
            key={destinoIndex}
            nte={guideType === "nte"}
            pcontas={guideType === "pcontas"}
            specialGuide={!!guideType}
            g={q.data}
            loading={false}
            error={null}
            protocolo={protocolo}
            destinoIndex={destinoIndex}
            showPrintButton={destinoIndex === 0}
          />
        ))
      )}
    </div>
  );
}
