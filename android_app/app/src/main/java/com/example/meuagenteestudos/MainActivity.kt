package com.example.meuagenteestudos

import android.graphics.Typeface
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.button.MaterialButton
import com.google.android.material.chip.Chip
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var engine: StudyAgentEngine
    private lateinit var llMessages: LinearLayout
    private lateinit var scrollChat: ScrollView
    private lateinit var etMessage: EditText
    private lateinit var tvModeStatus: TextView
    private lateinit var btnToggleTrace: MaterialButton

    private var showTrace = true
    private val executor = Executors.newSingleThreadExecutor()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        engine = StudyAgentEngine(this)
        llMessages = findViewById(R.id.llMessages)
        scrollChat = findViewById(R.id.scrollChat)
        etMessage = findViewById(R.id.etMessage)
        tvModeStatus = findViewById(R.id.tvModeStatus)
        btnToggleTrace = findViewById(R.id.btnToggleTrace)

        updateModeStatus()

        findViewById<MaterialButton>(R.id.btnSend).setOnClickListener { sendCurrentInput() }
        etMessage.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                sendCurrentInput()
                true
            } else {
                false
            }
        }

        findViewById<MaterialButton>(R.id.btnSkills).setOnClickListener { showSkillsDialog() }
        findViewById<MaterialButton>(R.id.btnTools).setOnClickListener { showToolsDialog() }
        findViewById<MaterialButton>(R.id.btnMemory).setOnClickListener { showMemoryDialog() }
        findViewById<MaterialButton>(R.id.btnConfig).setOnClickListener { showApiConfigDialog() }

        btnToggleTrace.setOnClickListener {
            showTrace = !showTrace
            btnToggleTrace.text = if (showTrace) "Trace: ON" else "Trace: OFF"
        }

        findViewById<Chip>(R.id.chipResumo).setOnClickListener { submitPrompt("Resumo sobre agentes de IA") }
        findViewById<Chip>(R.id.chipQuiz).setOnClickListener { submitPrompt("Gere um quiz sobre LLMs") }
        findViewById<Chip>(R.id.chipSalvar).setOnClickListener {
            submitPrompt("Salve uma anotação: Conceito de Tool | Tool é uma função executada pelo agente.")
        }
        findViewById<Chip>(R.id.chipListar).setOnClickListener { submitPrompt("Listar minhas anotações") }
        findViewById<Chip>(R.id.chipPlano).setOnClickListener { submitPrompt("Monte um plano de 2 horas por 5 dias") }

        addAgentBubble(
            answer = "Olá! Este é o seu app didático de agentes com LLM.\n\n" +
                "Toque nos atalhos abaixo para testar na prática:\n" +
                "• Skills (resumo e quiz)\n" +
                "• Tools (salvar/listar anotações e plano de estudo)\n" +
                "• Memória e Trace passo a passo\n\n" +
                "Funciona 100% offline agora e também pode se conectar à API Python pelo botão API.",
            trace = listOf(
                "[INÍCIO] Modelo carregado: mock-estudos-v1",
                "[SKILLS] quiz, resumo",
                "[TOOLS] salvar_anotacao, listar_anotacoes, buscar_anotacao, calcular_plano_estudo"
            )
        )
    }

    override fun onDestroy() {
        super.onDestroy()
        executor.shutdown()
    }

    private fun updateModeStatus() {
        val url = engine.apiBaseUrl
        tvModeStatus.text = if (url.isBlank()) {
            "Modelo: mock-estudos-v1 • Offline"
        } else {
            "API Python configurada • fallback offline"
        }
    }

    private fun sendCurrentInput() {
        val text = etMessage.text.toString().trim()
        if (text.isEmpty()) return
        etMessage.setText("")
        submitPrompt(text)
    }

    private fun submitPrompt(text: String) {
        addUserBubble(text)
        executor.execute {
            val result = engine.run(text)
            runOnUiThread {
                addAgentBubble(result.answer, result.trace)
            }
        }
    }

    private fun addUserBubble(text: String) {
        val wrapper = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.END
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(10)
                leftMargin = dp(48)
            }
        }
        val tv = TextView(this).apply {
            this.text = text
            setTextColor(ContextCompat.getColor(context, android.R.color.white))
            textSize = 15f
            background = ContextCompat.getDrawable(context, R.drawable.bg_bubble_user)
            setPadding(dp(14), dp(10), dp(14), dp(10))
        }
        wrapper.addView(tv)
        llMessages.addView(wrapper)
        scrollToBottom()
    }

    private fun addAgentBubble(answer: String, trace: List<String>) {
        val wrapper = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.START
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(12)
                rightMargin = dp(32)
            }
        }

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = ContextCompat.getDrawable(context, R.drawable.bg_bubble_agent)
            setPadding(dp(14), dp(10), dp(14), dp(10))
        }

        if (showTrace && trace.isNotEmpty()) {
            val traceTv = TextView(this).apply {
                text = "TRACE\n" + trace.joinToString("\n")
                setTextColor(ContextCompat.getColor(context, R.color.trace_text))
                typeface = Typeface.MONOSPACE
                textSize = 11f
                background = ContextCompat.getDrawable(context, R.drawable.bg_trace)
                setPadding(dp(10), dp(8), dp(10), dp(8))
                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply {
                    bottomMargin = dp(8)
                }
            }
            card.addView(traceTv)
        }

        val answerTv = TextView(this).apply {
            text = answer
            setTextColor(ContextCompat.getColor(context, R.color.text_primary))
            textSize = 15f
            setLineSpacing(dp(2).toFloat(), 1f)
        }
        card.addView(answerTv)

        wrapper.addView(card)
        llMessages.addView(wrapper)
        scrollToBottom()
    }

    private fun showSkillsDialog() {
        val body = engine.skills.joinToString("\n\n") { "• ${it.first}\n  ${it.second}" }
        AlertDialog.Builder(this)
            .setTitle("Skills carregadas")
            .setMessage(body)
            .setPositiveButton("Fechar", null)
            .show()
    }

    private fun showToolsDialog() {
        val body = engine.tools.joinToString("\n\n") { "• ${it.first}\n  ${it.second}" }
        AlertDialog.Builder(this)
            .setTitle("Tools disponíveis")
            .setMessage(body)
            .setPositiveButton("Fechar", null)
            .show()
    }

    private fun showMemoryDialog() {
        AlertDialog.Builder(this)
            .setTitle("Memória (${engine.memoryMessages.size} msg)")
            .setMessage(engine.getMemorySummary())
            .setNegativeButton("Limpar memória") { _, _ ->
                engine.clearMemory()
                addAgentBubble("Memória de curto prazo limpa.", listOf("[MEMÓRIA] Histórico zerado."))
            }
            .setPositiveButton("Fechar", null)
            .show()
    }

    private fun showApiConfigDialog() {
        val input = EditText(this).apply {
            hint = "Ex: http://192.168.0.10:8000"
            setText(engine.apiBaseUrl)
            setPadding(dp(18), dp(12), dp(18), dp(12))
        }
        AlertDialog.Builder(this)
            .setTitle("Conectar API Python (opcional)")
            .setMessage("Deixe vazio para usar o agente offline no próprio aparelho. Para conectar ao `api_server.py` no seu PC, informe o endereço HTTP.")
            .setView(input)
            .setNegativeButton("Usar offline") { _, _ ->
                engine.apiBaseUrl = ""
                updateModeStatus()
            }
            .setPositiveButton("Salvar") { _, _ ->
                engine.apiBaseUrl = input.text.toString()
                updateModeStatus()
            }
            .show()
    }

    private fun scrollToBottom() {
        scrollChat.post { scrollChat.fullScroll(View.FOCUS_DOWN) }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
}
