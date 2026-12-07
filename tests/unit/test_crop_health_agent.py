"""P26: crop health agent. Guide section for the symptom, dose from the table, escalate without a guide."""

from _pack_tools import FakeKnowledge, PackTools, ask, farmer, load_orchestrator, trace_agents

load_orchestrator()

from kv_orchestrator.agents.crop_health import _sections, best_section, products_in, section_heading  # noqa: E402

# Lines as the PDF/DOCX parsers return them (soybean guide is Hindi, cotton guide English).
SOYBEAN_TEXT = "\n".join([
    "यह प्रशिक्षण के लिए बनाया गया काल्पनिक (synthetic) दस्तावेज़ है।",
    "2.",
    "पीलामोज़ेकरोग(Yellow Mosaic)",
    "पहचान: पत्तियों पर पीले और हरे धब्बे, पौधा छोटा रह जाता है। यह रोग सफ़ेद मक्खी से फैलता है।",
    "उपाय:",
    "सफ़ेद मक्खी ज़्यादा होने पर Imidrin 17.8 SL का छिड़काव करें। मात्रा के लिए “dose_limits” तालिका देखें।",
    "3.",
    "गेरुआरोग(Rust)",
    "पहचान: पत्तियों की निचली सतह पर भूरे-लाल छोटे दाने जैसे धब्बे, जो हाथ लगाने पर पाउडर छोड़ते हैं।",
    "उपाय:",
    "लक्षण दिखते ही Tebucarb 25 EC का छिड़काव करें। अधिकतम मात्रा “dose_limits” तालिका के अनुसार ही।",
    "कटाई से 30 दिन पहले छिड़काव बंद करें।",
])
COTTON_TEXT = "\n".join([
    "Synthetic training document.",
    "Local names: gulabi sundi (Hindi), bond ali (Marathi), gulabi rangu purugu (Telugu).",
    "Signs: Rosette (twisted) flowers. Pink larvae inside when a boll is opened.",
    "Monitoring: Install 2 pheromone traps per acre from 45 days after sowing.",
    "Spray Florimectin 5 SG when the trap count crosses the action level.",
    "Signs: Tiny white insects under leaves that fly up when the plant is shaken.",
    "Spray Imidrin 17.8 SL only when there are more than 8 adults per leaf.",
])


def _chunk(text, crop, file_name, title):
    return {
        "doc_id": f"KB-CROP-{crop.upper()}", "title": title, "file_name": file_name, "section": title,
        "page": 1, "effective_from": "2026-05-01", "is_current": True, "crop": crop, "score": 0.74, "text": text,
    }


SOYBEAN = _chunk(SOYBEAN_TEXT, "soybean", "soybean_guide_hi.pdf", "सोयाबीन फसल मार्गदर्शिका")
COTTON = _chunk(COTTON_TEXT, "cotton", "cotton_pest_guide_en.docx", "Cotton Pest Management Guide")


def test_guide_splits_into_one_section_per_problem():
    sections = _sections(SOYBEAN_TEXT)
    assert len(sections) == 2
    assert sections[1].startswith("3.\nगेरुआरोग(Rust)")
    assert products_in(sections[1]) == ["Tebucarb 25 EC"]


def test_symptom_words_pick_the_rust_section():
    section = best_section(SOYBEAN_TEXT, {"पत्तियों", "नीचे", "भूरे", "पाउडर", "दाने"})
    assert "गेरुआ" in section and "Imidrin" not in section


def test_soybean_rust_from_hindi_guide_with_dose_from_table():
    tools = PackTools("F0001")
    response = ask(
        "सोयाबीन की पत्तियों के नीचे भूरे पाउडर जैसे दाने हैं, क्या करूँ?",
        farmer("F0001", "Indore", "hi"),
        tools,
        FakeKnowledge([SOYBEAN]),
    )
    text = response["answer_text"]
    for token in ("गेरुआ", "Rust", "Tebucarb", "250", "200", "30"):
        assert token in text
    assert trace_agents(response)[:2] == ["crop_health", "inputs_spraying"]
    files = [source["file"] for source in response["sources"]]
    assert files[0] == "soybean_guide_hi.pdf" and "dose_limits.csv" in files


def test_tamil_rust_question_uses_the_glossary():
    tools = PackTools("F0033")
    response = ask(
        "சோயாபீன் இலையில் துரு நோய் வந்தால் என்ன செய்வது?",
        farmer("F0033", "Thanjavur", "ta"),
        tools,
        FakeKnowledge([SOYBEAN]),
    )
    assert ("glossary_lookup", {"term": "துரு நோய்"}) in tools.calls
    assert "Tebucarb" in response["answer_text"] and "250" in response["answer_text"]


def test_telugu_pink_bollworm_picks_florimectin_not_imidrin():
    response = ask(
        "పత్తిలో గులాబీ రంగు పురుగు ఉంది, ఏం చేయాలి?",
        farmer("F0023", "Warangal", "te"),
        PackTools("F0023"),
        FakeKnowledge([COTTON]),
    )
    text = response["answer_text"]
    assert "pheromone" in text and "Florimectin" in text and "80 g" in text
    assert "Imidrin" not in text


def test_turmeric_has_no_guide_and_escalates():
    tools = PackTools("F0036")
    response = ask(
        "My turmeric leaves have strange spots, what should I spray?",
        farmer("F0036", "Erode"),
        tools,
        FakeKnowledge([SOYBEAN, COTTON]),  # retrieval finds other crops only
    )
    assert response["outcome"] == "escalated"
    assert response["verdict"]["rule_id"] == "S12" and response["ticket"]
    assert "expert" in response["answer_text"]
    assert not any(name.startswith("get_dose") for name in tools.tools_called())


def test_no_knowledge_service_escalates_too():
    response = ask("सोयाबीन के पत्तों पर धब्बे हैं", farmer("F0001", "Indore", "hi"), PackTools("F0001"), FakeKnowledge([]))
    assert response["outcome"] == "escalated"


def test_unclear_crop_escalates_instead_of_guessing():
    # pesticide_safety_policy.md section 5: an unclear problem gets no spray advice.
    tools = PackTools("F0035")
    response = ask("What is this disease on my leaves?", farmer("F0035", "Erode"), tools, FakeKnowledge([COTTON]))
    assert response["outcome"] == "escalated" and response["ticket"]
    assert "Florimectin" not in response["answer_text"] and "spray" not in response["answer_text"].lower()


def test_citation_names_the_quoted_section():
    cotton = "1. Pink bollworm\nLocal names: gulabi sundi (Hindi).\nSigns: Rosette flowers.\n2. Whitefly\nSigns: Yellow leaves."
    sections = _sections(cotton)
    assert [section_heading(section) for section in sections] == ["1. Pink bollworm", "2. Whitefly"]
    assert section_heading("3.\nगेरुआरोग(Rust)\nपहचान: भूरे-लाल धब्बे।") == "3. गेरुआरोग(Rust)"


def test_section_without_a_heading_falls_back_to_its_first_words():
    heading = section_heading("Local names: kulai noi (Tamil). Signs: spindle-shaped spots on leaves with grey centres.")
    assert heading.startswith("Local names: kulai noi") and len(heading) <= 63
