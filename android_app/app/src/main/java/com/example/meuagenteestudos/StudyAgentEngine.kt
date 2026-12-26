package com.example.meuagenteestudos

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.max
import kotlin.math.roundToInt

data class MemoryMessage(
    val role: String,
    val content: String,
    val detail: String = ""
)

data class AgentResult(
    val answer: String,
    val trace: List<String>,
    val source: String
)

/**
 * Espelho didático da arquitetura Python (agent.py, models.py, skill_loader.py, tools.py, memory.py)
 * rodando diretamente no Android offline, com opção de conectar à API Python (api_server.py).
 */
class StudyAgentEngine(private val context: Context) {

    private val prefs = context.getSharedPreferences("meu_agente_estudos_prefs", Context.MODE_PRIVATE)
    private val notesKey = "notas_json"

    val memoryMessages = mutableListOf<MemoryMessage>()

    val skills = listOf(
        "resumo" to "Cria resumos didáticos com TL;DR, 3 pontos-chave e analogia.",
        "quiz" to "Gera 3 perguntas de múltipla escolha com gabarito explicado."
    )

    val tools = listOf(
        "salvar_anotacao" to "Salva uma anotação no armazenamento local do app.",
        "listar_anotacoes" to "Lista todas as anotações salvas.",
        "buscar_anotacao" to "Busca anotações por palavra-chave.",
        "calcular_plano_estudo" to "Calcula horas totais e blocos Pomodoro."
    )

    var apiBaseUrl: String
        get() = prefs.getString("api_base_url", "") ?: ""
        set(value) = prefs.edit().putString("api_base_url", value.trim().trimEnd('/')).apply()

    fun clearMemory() {
        memoryMessages.clear()
    }

    fun getMemorySummary(): String {
        if (memoryMessages.isEmpty()) return "Memória de curto prazo vazia."
        return memoryMessages.mapIndexed { idx, m ->
            val preview = m.content.replace("\n", " ").take(80)
            "${idx + 1}. [${m.role}] $preview"
        }.joinToString("\n")
    }

    fun run(userMessage: String): AgentResult {
        val baseUrl = apiBaseUrl
        if (baseUrl.isNotBlank()) {
            val remote = tryRemoteChat(baseUrl, userMessage)
            if (remote != null) {
                memoryMessages.add(MemoryMessage("user", userMessage))
                memoryMessages.add(MemoryMessage("assistant", remote.answer))
                trimMemory()
                return remote
            }
        }
        return runLocal(userMessage)
    }

    private fun tryRemoteChat(baseUrl: String, userMessage: String): AgentResult? {
        return try {
            val url = URL("$baseUrl/chat")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 4000
                readTimeout = 8000
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            val payload = JSONObject().put("message", userMessage).toString()
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(payload) }

            if (conn.responseCode !in 200..299) return null

            val bodyText = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use {
                it.readText()
            }
            val json = JSONObject(bodyText)
            val answer = json.optString("answer", "")
            val traceArr = json.optJSONArray("trace") ?: JSONArray()
            val traceList = mutableListOf<String>()
            for (i in 0 until traceArr.length()) {
                traceList.add(traceArr.optString(i))
            }
            traceList.add(0, "[REDE] Conectado à API Python: $baseUrl")
            AgentResult(answer = answer, trace = traceList, source = "api-remota")
        } catch (_: Exception) {
            null
        }
    }

    private fun runLocal(userMessage: String): AgentResult {
        val trace = mutableListOf<String>()
        val lower = userMessage.lowercase(Locale("pt", "BR"))

        // 1. Memória
        memoryMessages.add(MemoryMessage("user", userMessage))
        trimMemory()
        trace.add("[MEMÓRIA] Mensagem adicionada (total=${memoryMessages.size}).")

        // 2. Skill (progressive disclosure)
        val activeSkill = when {
            listOf("quiz", "perguntas", "questões", "questoes", "simulado", "teste").any { lower.contains(it) } -> "quiz"
            listOf("resum", "expliq", "o que é", "o que e", "entender").any { lower.contains(it) } -> "resumo"
            else -> null
        }
        if (activeSkill != null) {
            trace.add("[SKILL] Carregada skill '$activeSkill' (SKILL.md).")
        } else {
            trace.add("[SKILL] Nenhuma skill específica necessária neste turno.")
        }

        // 3. Modelo passo 1 -> decide se chama uma Tool
        trace.add("[MODELO] Passo 1: chamando 'mock-estudos-v1' com ${memoryMessages.size + 1} msg(s) e ${tools.size} tool(s).")

        val toolCall = detectToolCall(userMessage, lower)
        if (toolCall != null) {
            val (toolName, argsDesc, resultText) = toolCall
            memoryMessages.add(MemoryMessage("assistant", "", "tool_call=$toolName($argsDesc)"))
            trace.add("[TOOL] Executando `$toolName($argsDesc)`...")
            memoryMessages.add(MemoryMessage("tool", resultText, toolName))
            val firstLine = resultText.lineSequence().firstOrNull().orEmpty()
            trace.add("[TOOL] Retorno adicionado à memória: $firstLine")

            // Modelo passo 2 -> lê o retorno da tool e responde
            trace.add("[MODELO] Passo 2: formulando resposta final com o retorno da tool.")
            val finalAnswer = "Pronto! Usei a ferramenta `$toolName` e aqui está o resultado:\n\n$resultText"
            memoryMessages.add(MemoryMessage("assistant", finalAnswer))
            trimMemory()
            trace.add("[AGENTE] Resposta final salva na memória.")
            return AgentResult(answer = finalAnswer, trace = trace, source = "local-offline")
        }

        // 4. Sem tool -> responde com skill (se ativa) ou orientação geral
        val answer = when (activeSkill) {
            "quiz" -> buildQuiz(extractTopic(userMessage, "LLMs e Agentes"))
            "resumo" -> buildSummary(extractTopic(userMessage, "Agentes de IA"))
            else -> {
                val userTurns = memoryMessages.count { it.role == "user" }
                "Recebi sua mensagem (turno #$userTurns na memória): \"$userMessage\".\n\n" +
                    "Toque nos atalhos acima ou tente:\n" +
                    "• Resumo sobre agentes de IA\n" +
                    "• Gere um quiz sobre LLMs\n" +
                    "• Salve uma anotação: Título | Conteúdo\n" +
                    "• Listar minhas anotações\n" +
                    "• Monte um plano de 2 horas por 5 dias"
            }
        }
        memoryMessages.add(MemoryMessage("assistant", answer))
        trimMemory()
        trace.add("[AGENTE] Resposta final gerada e salva na memória.")
        return AgentResult(answer = answer, trace = trace, source = "local-offline")
    }

    private fun detectToolCall(userMessage: String, lower: String): Triple<String, String, String>? {
        if (listOf("listar", "minhas anota", "ver anota", "quais notas", "ver notas").any { lower.contains(it) }) {
            return Triple("listar_anotacoes", "{}", listNotes())
        }
        if (lower.startsWith("buscar ") || lower.startsWith("procurar ") || lower.startsWith("pesquisar ")) {
            val term = userMessage.replace(Regex("^(buscar|procurar|pesquisar)\\s+", RegexOption.IGNORE_CASE), "")
                .replace(Regex("^(anota[cç][õo]es\\s+)?(sobre|por)\\s+", RegexOption.IGNORE_CASE), "")
                .trim()
                .ifBlank { "estudo" }
            return Triple("buscar_anotacao", "termo='$term'", searchNotes(term))
        }
        if (listOf("salva", "anota", "lembra").any { lower.contains(it) }) {
            val (title, content) = parseNote(userMessage)
            return Triple("salvar_anotacao", "titulo='$title'", saveNote(title, content))
        }
        if (listOf("plano", "pomodoro", "horas", "cronograma").any { lower.contains(it) }) {
            val hoursMatch = Regex("(\\d+(?:[.,]\\d+)?)\\s*(?:h|hora|horas)").find(lower)
            val daysMatch = Regex("(\\d+)\\s*(?:d|dia|dias)").find(lower)
            if (hoursMatch != null && daysMatch != null) {
                val hours = hoursMatch.groupValues[1].replace(",", ".").toDoubleOrNull() ?: return null
                val days = daysMatch.groupValues[1].toIntOrNull() ?: return null
                return Triple(
                    "calcular_plano_estudo",
                    "horas_por_dia=$hours, dias=$days",
                    calculateStudyPlan(hours, days)
                )
            }
        }
        return null
    }

    private fun loadNotesArray(): JSONArray {
        val raw = prefs.getString(notesKey, "[]") ?: "[]"
        return try {
            JSONArray(raw)
        } catch (_: Exception) {
            JSONArray()
        }
    }

    private fun saveNote(title: String, content: String): String {
        val arr = loadNotesArray()
        val id = (arr.length() + 1).toString()
        val timestamp = SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.getDefault()).format(Date())
        val obj = JSONObject()
            .put("id", id)
            .put("titulo", title.trim())
            .put("conteudo", content.trim())
            .put("criada_em", timestamp)
        arr.put(obj)
        prefs.edit().putString(notesKey, arr.toString()).apply()
        return "Anotação #$id salva no app: '${title.trim()}'."
    }

    private fun listNotes(): String {
        val arr = loadNotesArray()
        if (arr.length() == 0) return "Nenhuma anotação salva ainda."
        val lines = mutableListOf<String>()
        for (i in 0 until arr.length()) {
            val n = arr.getJSONObject(i)
            lines.add("• #${n.optString("id")} | ${n.optString("titulo")} (${n.optString("criada_em")}): ${n.optString("conteudo")}")
        }
        return "Anotações salvas:\n" + lines.joinToString("\n")
    }

    private fun searchNotes(term: String): String {
        val arr = loadNotesArray()
        val q = term.lowercase(Locale("pt", "BR"))
        val found = mutableListOf<String>()
        for (i in 0 until arr.length()) {
            val n = arr.getJSONObject(i)
            val title = n.optString("titulo")
            val content = n.optString("conteudo")
            if (title.lowercase(Locale("pt", "BR")).contains(q) || content.lowercase(Locale("pt", "BR")).contains(q)) {
                found.add("• #${n.optString("id")} | $title: $content")
            }
        }
        if (found.isEmpty()) return "Nenhuma anotação encontrada contendo '$term'."
        return "Resultados para '$term':\n" + found.joinToString("\n")
    }

    private fun calculateStudyPlan(hoursPerDay: Double, days: Int): String {
        if (hoursPerDay <= 0 || days <= 0) {
            return "Informe valores positivos para horas por dia e dias."
        }
        val total = hoursPerDay * days
        val pomodoros = max(1, ((hoursPerDay * 60.0) / 30.0).roundToInt())
        return "Plano calculado: ${formatNum(hoursPerDay)}h/dia por $days dias = ${formatNum(total)}h no total.\n" +
            "Sugestão: cerca de $pomodoros bloco(s) Pomodoro por dia (25 min foco + 5 min pausa)."
    }

    private fun formatNum(value: Double): String {
        return if (value % 1.0 == 0.0) value.toInt().toString() else value.toString()
    }

    private fun parseNote(text: String): Pair<String, String> {
        val afterColon = if (text.contains(":")) text.substringAfter(":").trim() else text
        if (afterColon.contains("|")) {
            val t = afterColon.substringBefore("|").trim().ifBlank { "Estudo" }
            val c = afterColon.substringAfter("|").trim().ifBlank { afterColon }
            return t to c
        }
        val cleaned = afterColon.replace(
            Regex("^(salve|salvar|anote|anotar|lembre)\\s+(uma\\s+anota[cç][aã]o\\s+)?(sobre\\s+)?", RegexOption.IGNORE_CASE),
            ""
        ).trim()
        val words = cleaned.split(Regex("\\s+")).filter { it.isNotBlank() }
        val title = words.take(3).joinToString(" ").replaceFirstChar { it.uppercase() }.ifBlank { "Anotação" }
        return title to cleaned.ifBlank { text }
    }

    private fun extractTopic(text: String, default: String): String {
        val match = Regex("(?:sobre|de|da|do)\\s+(.+)$", RegexOption.IGNORE_CASE).find(text)
        return match?.groupValues?.get(1)?.trim(' ', '?', '!', '.') ?: default
    }

    private fun buildSummary(topic: String): String {
        return "Em resumo (TL;DR): '$topic' fica simples quando dividimos em entrada, processamento e resultado.\n\n" +
            "3 pontos-chave:\n" +
            "1. Base: cada conceito em '$topic' resolve um problema específico.\n" +
            "2. Fluxo: o modelo decide, skills ensinam como agir e tools executam ações reais.\n" +
            "3. Prática: testar exemplos pequenos fixa muito mais rápido.\n\n" +
            "Analogia: pense num assistente numa mesa — cérebro = modelo, caderno = skill, calculadora/agenda = tools, folhas = memória.\n\n" +
            "Próximo passo: toque em Quiz para testar o que você fixou!"
    }

    private fun buildQuiz(topic: String): String {
        return "Quiz rápido sobre: $topic\n\n" +
            "1) Qual é o papel de uma Tool (ferramenta)?\n" +
            "A) Guardar estilo de escrita\n" +
            "B) Executar ações reais (salvar notas, cálculos)\n" +
            "C) Substituir o modelo de linguagem\n\n" +
            "2) O que é uma Skill?\n" +
            "A) Instruções reutilizáveis carregadas sob demanda\n" +
            "B) A senha da API\n" +
            "C) Uma placa de vídeo\n\n" +
            "3) Por que enviamos a Memória (messages) a cada turno?\n" +
            "A) Porque o modelo não lembra sozinho das mensagens anteriores\n" +
            "B) Apenas para aumentar o código\n" +
            "C) Para não usar funções\n\n" +
            "Gabarito explicado:\n" +
            "• 1: B — Tools conectam o modelo ao mundo real.\n" +
            "• 2: A — Skills empacotam boas práticas.\n" +
            "• 3: A — O histórico mantém o contexto da conversa."
    }

    private fun trimMemory() {
        if (memoryMessages.size > 20) {
            val trimmed = memoryMessages.takeLast(20)
            memoryMessages.clear()
            memoryMessages.addAll(trimmed)
        }
    }
}
