"""Idempotent seed: diretorias, veículos e motoristas de exemplo (só insere se a coleção estiver vazia)."""
import asyncio
import uuid

from lib.db import db, ensure_indexes

DIRETORIAS = ["DIPE - Diretoria Pedagógica", "DAFI - Diretoria Administrativa e Financeira",
              "DIPE - Inspeção Escolar", "DIRE - Diretoria de Pessoal", "Gabinete"]
VEHICLES = [("Fiat Cronos", "ABC-1D23", 5), ("Chevrolet Spin", "DEF-4G56", 5),
            ("Renault Duster", "GHI-7J89", 5)]
DRIVERS = [("José Antônio Silva", "(31) 99999-1001", "01234567890"),
           ("Marcos Pereira", "(31) 99999-1002", "09876543210"),
           ("Carlos Eduardo Souza", "(31) 99999-1003", "11223344556")]


async def main():
    await ensure_indexes()
    if not await db.diretorias.count_documents({}):
        await db.diretorias.insert_many([{"id": str(uuid.uuid4()), "nome": n} for n in DIRETORIAS])
    if not await db.vehicles.count_documents({}):
        await db.vehicles.insert_many([{"id": str(uuid.uuid4()), "modelo": m, "placa": p, "vagas": v, "ativo": True}
                                       for m, p, v in VEHICLES])
    if not await db.drivers.count_documents({}):
        await db.drivers.insert_many([{"id": str(uuid.uuid4()), "nome": n, "telefone": t, "cnh": c, "ativo": True}
                                      for n, t, c in DRIVERS])
    print("seed ok")


if __name__ == "__main__":
    asyncio.run(main())
