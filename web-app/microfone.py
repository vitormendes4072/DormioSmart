"""Consentimento separado e lista fechada para o resumo acústico."""
import math
from uuid import UUID

VERSAO = "microfone-v1"
PENDENTE = "consentimento_microfone_pendente"
CAMPOS = {"aceite", "estado", "rpm", "fonte"}
ESTADOS = {"detectada", "nao_detectada", "inconclusiva"}
FONTES = {"UNPROCESSED", "VOICE_RECOGNITION", "DEFAULT", "MIC", "outra", "mista"}


def validar(medida):
    if not isinstance(medida, dict) or medida.keys() != CAMPOS:
        return False
    try:
        if str(UUID(medida["aceite"])) != medida["aceite"]:
            return False
    except (TypeError, AttributeError, ValueError):
        return False
    estado, rpm, fonte = medida["estado"], medida["rpm"], medida["fonte"]
    if not isinstance(estado, str) or estado not in ESTADOS:
        return False
    if not isinstance(fonte, str) or fonte not in FONTES:
        return False
    if estado != "detectada":
        return rpm is None
    return type(rpm) in (int, float) and 9 <= rpm <= 24 and math.isfinite(rpm)


def recibo_vigente(client, usuario_id):
    resposta = (client.table("consentimentos_microfone")
                .select("aceite,versao,aceito_em")
                .eq("user_id", usuario_id).eq("versao", VERSAO)
                .is_("revogado_em", "null").limit(1).execute())
    return resposta.data[0] if resposta.data else None
