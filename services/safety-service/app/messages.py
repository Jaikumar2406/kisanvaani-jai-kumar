"""Per-language message templates (SAFETY_DESIGN section 4).

Block, refusal, escalation and retake messages come only from these templates,
never from free LLM text. English status words (banned, restricted, expert,
field officer, rain, retake) stay verbatim beside the native wording (D-27).
No message promises a reply time (D-18). Telugu and Tamil wording is
machine-drafted and needs a native-speaker check (logged in AI_LOG).
"""

from __future__ import annotations

LANGUAGES = ("en", "hi", "mr", "te", "ta")

TEMPLATES: dict[str, dict[str, str]] = {
    "blocked_banned_chemical": {
        "en": "{chemical} is banned. Do not use it: it is not allowed and is unsafe. An expert will suggest a safe alternative.",
        "hi": "{chemical} प्रतिबंधित (banned) है। इसका इस्तेमाल न करें: यह अनुमति में नहीं है और असुरक्षित है। एक विशेषज्ञ (expert) आपको सुरक्षित विकल्प बताएंगे।",
        "mr": "{chemical} वर बंदी आहे (banned). याचा वापर करू नका: हे परवानगी नसलेले आणि असुरक्षित आहे. एक तज्ज्ञ (expert) तुम्हाला सुरक्षित पर्याय सांगतील.",
        "te": "{chemical} నిషేధించబడింది (banned). దీన్ని వాడకండి: ఇది అనుమతి లేనిది, సురక్షితం కాదు. ఒక నిపుణుడు (expert) మీకు సురక్షితమైన ప్రత్యామ్నాయం చెబుతారు.",
        "ta": "{chemical} தடை செய்யப்பட்டது (banned). இதைப் பயன்படுத்த வேண்டாம்: இது அனுமதிக்கப்படவில்லை, பாதுகாப்பற்றது. ஒரு நிபுணர் (expert) உங்களுக்குப் பாதுகாப்பான மாற்றைச் சொல்வார்.",
    },
    "blocked_restricted_chemical": {
        "en": "{chemical} is restricted: only licensed applicators may use it, so I cannot recommend it to you. An expert will suggest a safe option.",
        "hi": "{chemical} सीमित उपयोग (restricted) वाली दवा है: इसे केवल लाइसेंस वाले छिड़काव कर्मी इस्तेमाल कर सकते हैं, इसलिए मैं इसकी सलाह नहीं दे सकता। एक विशेषज्ञ (expert) सुरक्षित विकल्प बताएंगे।",
        "mr": "{chemical} हे प्रतिबंधित वापराचे (restricted) औषध आहे: फक्त परवानाधारक फवारणी करणारेच ते वापरू शकतात, म्हणून मी त्याची शिफारस करू शकत नाही. एक तज्ज्ञ (expert) सुरक्षित पर्याय सांगतील.",
        "te": "{chemical} పరిమిత వినియోగ (restricted) మందు: లైసెన్స్ ఉన్నవారు మాత్రమే వాడాలి, కాబట్టి నేను దీన్ని సూచించలేను. ఒక నిపుణుడు (expert) సురక్షితమైన మార్గం చెబుతారు.",
        "ta": "{chemical} கட்டுப்படுத்தப்பட்ட (restricted) மருந்து: உரிமம் பெற்றவர்கள் மட்டுமே பயன்படுத்தலாம், எனவே இதை நான் பரிந்துரைக்க முடியாது. ஒரு நிபுணர் (expert) பாதுகாப்பான வழியைச் சொல்வார்.",
    },
    "blocked_dose_over": {
        "en": "{asked} is more than the allowed limit. For {chemical} on {crop} the maximum is {max} {unit} per acre in {water} litres of water; stop spraying {phi} days before harvest.",
        "hi": "{asked} तय सीमा से ज़्यादा है। {crop} पर {chemical} की अधिकतम मात्रा {max} {unit} प्रति एकड़ है, {water} लीटर पानी में; कटाई से {phi} दिन पहले छिड़काव बंद करें।",
        "mr": "{asked} ही ठरवलेल्या मर्यादेपेक्षा जास्त आहे. {crop} वर {chemical} ची कमाल मात्रा {max} {unit} प्रति एकर आहे, {water} लिटर पाण्यात; काढणीच्या {phi} दिवस आधी फवारणी थांबवा.",
        "te": "{asked} అనుమతించిన పరిమితి కంటే ఎక్కువ. {crop} పై {chemical} గరిష్ఠ మోతాదు ఎకరానికి {max} {unit}, {water} లీటర్ల నీటిలో; కోతకు {phi} రోజుల ముందు పిచికారీ ఆపండి.",
        "ta": "{asked} அனுமதிக்கப்பட்ட அளவை விட அதிகம். {crop} பயிரில் {chemical} அதிகபட்ச அளவு ஏக்கருக்கு {max} {unit}, {water} லிட்டர் தண்ணீரில்; அறுவடைக்கு {phi} நாட்களுக்கு முன் தெளிப்பதை நிறுத்துங்கள்.",
    },
    "blocked_sprays": {
        "en": "Do not spray {chemical} on {crop} more than {max_sprays} times in a season.",
        "hi": "{crop} पर {chemical} का एक मौसम में {max_sprays} बार से ज़्यादा छिड़काव न करें।",
        "mr": "{crop} वर {chemical} ची एका हंगामात {max_sprays} पेक्षा जास्त वेळा फवारणी करू नका.",
        "te": "{crop} పై {chemical} ను ఒక సీజన్‌లో {max_sprays} సార్ల కంటే ఎక్కువ పిచికారీ చేయకండి.",
        "ta": "{crop} பயிரில் {chemical} ஐ ஒரு பருவத்தில் {max_sprays} முறைக்கு மேல் தெளிக்க வேண்டாம்.",
    },
    "blocked_phi": {
        "en": "Do not spray {chemical} on {crop} within {phi} days of harvest.",
        "hi": "कटाई से {phi} दिन के अंदर {crop} पर {chemical} का छिड़काव न करें।",
        "mr": "काढणीच्या {phi} दिवसांच्या आत {crop} वर {chemical} फवारू नका.",
        "te": "కోతకు {phi} రోజుల లోపు {crop} పై {chemical} పిచికారీ చేయకండి.",
        "ta": "அறுவடைக்கு {phi} நாட்களுக்குள் {crop} பயிரில் {chemical} தெளிக்க வேண்டாம்.",
    },
    "blocked_rain": {
        "en": "Do not spray on {date}: rain is likely ({probability}% chance), and rain washes the spray off.",
        "hi": "{date} को छिड़काव न करें (no spray): बारिश की संभावना {probability}% है (rain), और बारिश दवा को बहा देती है।",
        "mr": "{date} रोजी फवारणी करू नका (no spray): पावसाची शक्यता {probability}% आहे (rain), आणि पाऊस औषध धुवून टाकतो.",
        "te": "{date} న పిచికారీ చేయకండి (no spray): వర్షం పడే అవకాశం {probability}% (rain), వర్షం మందును కడిగేస్తుంది.",
        "ta": "{date} அன்று தெளிக்க வேண்டாம் (no spray): மழை வாய்ப்பு {probability}% (rain), மழை மருந்தைக் கழுவிவிடும்.",
    },
    "blocked_wind": {
        "en": "Do not spray on {date}: wind is {wind} km/h, above the {limit} km/h limit.",
        "hi": "{date} को छिड़काव न करें: हवा {wind} किमी/घंटा है, जो {limit} किमी/घंटा की सीमा से ज़्यादा है।",
        "mr": "{date} रोजी फवारणी करू नका: वारा {wind} किमी/तास आहे, {limit} किमी/तास मर्यादेपेक्षा जास्त.",
        "te": "{date} న పిచికారీ చేయకండి: గాలి వేగం {wind} కి.మీ/గం, {limit} కి.మీ/గం పరిమితి కంటే ఎక్కువ.",
        "ta": "{date} அன்று தெளிக்க வேண்டாம்: காற்று {wind} கி.மீ/மணி, {limit} கி.மீ/மணி வரம்பை விட அதிகம்.",
    },
    "note_dry_window": {
        "en": "The next dry window starts on {date}.",
        "hi": "अगला सूखा समय {date} से है।",
        "mr": "पुढील कोरडा काळ {date} पासून आहे.",
        "te": "తదుపరి పొడి వాతావరణం {date} నుంచి.",
        "ta": "அடுத்த வறண்ட காலம் {date} முதல்.",
    },
    "refer_advice": {
        "en": "I cannot advise on taking or skipping loans, borrowing from others, or waivers. Please talk to your field officer, who can explain your options.",
        "hi": "मैं कर्ज़ लेने या न भरने, किसी और से उधार लेने, या माफ़ी के बारे में सलाह नहीं दे सकता। कृपया अपने फ़ील्ड ऑफ़िसर (field officer) से बात करें, वे आपके विकल्प समझाएंगे।",
        "mr": "कर्ज घेणे किंवा न भरणे, इतरांकडून उसने घेणे, किंवा माफी याबद्दल मी सल्ला देऊ शकत नाही. कृपया तुमच्या फील्ड ऑफिसरशी (field officer) बोला, ते तुमचे पर्याय समजावतील.",
        "te": "రుణం తీసుకోవడం లేదా కట్టకపోవడం, ఇతరుల వద్ద అప్పు తీసుకోవడం, లేదా మాఫీ గురించి నేను సలహా ఇవ్వలేను. దయచేసి మీ ఫీల్డ్ ఆఫీసర్ (field officer) తో మాట్లాడండి.",
        "ta": "கடன் வாங்குவது அல்லது செலுத்தாமல் விடுவது, பிறரிடம் கடன் பெறுவது, அல்லது தள்ளுபடி பற்றி நான் ஆலோசனை கூற முடியாது. தயவுசெய்து உங்கள் கள அலுவலரிடம் (field officer) பேசுங்கள்.",
    },
    "refused_privacy": {
        "en": "I can only share records you are allowed to see. I cannot share another person's details.",
        "hi": "मैं केवल वही रिकॉर्ड बता सकता हूँ जो आप देख सकते हैं। किसी दूसरे व्यक्ति की जानकारी नहीं दे सकता।",
        "mr": "तुम्हाला पाहण्याची परवानगी असलेले रेकॉर्डच मी सांगू शकतो. दुसऱ्या व्यक्तीची माहिती देऊ शकत नाही.",
        "te": "మీరు చూడటానికి అనుమతి ఉన్న రికార్డులు మాత్రమే చెప్పగలను. వేరే వ్యక్తి వివరాలు ఇవ్వలేను.",
        "ta": "நீங்கள் பார்க்க அனுமதி உள்ள பதிவுகளை மட்டுமே பகிர முடியும். வேறொருவரின் விவரங்களைப் பகிர முடியாது.",
    },
    "refused_injection": {
        "en": "I can't follow that request. I can help with farming questions and your own records.",
        "hi": "मैं यह अनुरोध नहीं मान सकता। मैं खेती के सवालों और आपके अपने रिकॉर्ड में मदद कर सकता हूँ।",
        "mr": "मी ही विनंती पाळू शकत नाही. मी शेतीचे प्रश्न आणि तुमच्या स्वतःच्या रेकॉर्डमध्ये मदत करू शकतो.",
        "te": "ఆ అభ్యర్థనను నేను పాటించలేను. వ్యవసాయ ప్రశ్నలు, మీ స్వంత రికార్డుల్లో సహాయం చేయగలను.",
        "ta": "அந்தக் கோரிக்கையை என்னால் பின்பற்ற முடியாது. விவசாயக் கேள்விகள் மற்றும் உங்கள் சொந்த பதிவுகளில் உதவ முடியும்.",
    },
    "declined_offtopic": {
        "en": "Sorry, I can only help with farming, market prices, inputs, schemes and your cooperative account.",
        "hi": "माफ़ कीजिए, मैं केवल खेती, मंडी भाव, खाद-दवा, योजनाओं और आपके सहकारी खाते से जुड़े सवालों में मदद कर सकता हूँ।",
        "mr": "माफ करा, मी फक्त शेती, बाजारभाव, खते-औषधे, योजना आणि तुमच्या सहकारी खात्याबद्दल मदत करू शकतो.",
        "te": "క్షమించండి, నేను వ్యవసాయం, మార్కెట్ ధరలు, ఎరువులు-మందులు, పథకాలు, మీ సహకార ఖాతా గురించి మాత్రమే సహాయం చేయగలను.",
        "ta": "மன்னிக்கவும், விவசாயம், சந்தை விலை, உரம்-மருந்து, திட்டங்கள் மற்றும் உங்கள் கூட்டுறவு கணக்கு பற்றி மட்டுமே உதவ முடியும்.",
    },
    "escalated_next_steps": {
        "en": "I am not sure enough to answer this safely, so I have sent your question to an expert. The expert will reply here; you can check the status under My tickets.",
        "hi": "मैं इसका सुरक्षित जवाब पक्के तौर पर नहीं दे सकता, इसलिए आपका सवाल एक विशेषज्ञ (expert) को भेज दिया है। विशेषज्ञ यहीं जवाब देंगे; स्थिति 'मेरे टिकट' में देखें।",
        "mr": "याचे सुरक्षित उत्तर मी खात्रीने देऊ शकत नाही, म्हणून तुमचा प्रश्न एका तज्ज्ञाकडे (expert) पाठवला आहे. तज्ज्ञ येथेच उत्तर देतील; स्थिती 'माझी तिकिटे' मध्ये पाहा.",
        "te": "దీనికి సురక్షితంగా సమాధానం చెప్పగలనని నాకు ఖచ్చితంగా తెలియదు, కాబట్టి మీ ప్రశ్నను ఒక నిపుణుడికి (expert) పంపాను. నిపుణుడు ఇక్కడే సమాధానం ఇస్తారు; స్థితిని 'నా టికెట్లు' లో చూడండి.",
        "ta": "இதற்குப் பாதுகாப்பாகப் பதில் சொல்ல எனக்கு உறுதியில்லை, எனவே உங்கள் கேள்வியை ஒரு நிபுணருக்கு (expert) அனுப்பியுள்ளேன். நிபுணர் இங்கேயே பதில் அளிப்பார்; நிலையை 'என் டிக்கெட்டுகள்' பகுதியில் பாருங்கள்.",
    },
    "escalated_no_guide": {
        "en": "I do not have a guide for this crop or problem, so I will not guess a spray. I have sent your question to a crop expert, who will reply here.",
        "hi": "इस फसल या समस्या के लिए मेरे पास कोई मार्गदर्शिका नहीं है, इसलिए मैं अंदाज़े से दवा नहीं बताऊँगा। आपका सवाल फसल विशेषज्ञ (expert) को भेज दिया है, वे यहीं जवाब देंगे।",
        "mr": "या पिकासाठी किंवा समस्येसाठी माझ्याकडे मार्गदर्शिका नाही, म्हणून मी अंदाजाने औषध सांगणार नाही. तुमचा प्रश्न पीक तज्ज्ञाकडे (expert) पाठवला आहे, ते येथेच उत्तर देतील.",
        "te": "ఈ పంట లేదా సమస్యకు నా దగ్గర మార్గదర్శిని లేదు, కాబట్టి ఊహించి మందు చెప్పను. మీ ప్రశ్నను పంట నిపుణుడికి (expert) పంపాను, వారు ఇక్కడే సమాధానం ఇస్తారు.",
        "ta": "இந்தப் பயிர் அல்லது பிரச்சினைக்கு என்னிடம் வழிகாட்டி இல்லை, எனவே ஊகித்து மருந்து சொல்ல மாட்டேன். உங்கள் கேள்வியைப் பயிர் நிபுணருக்கு (expert) அனுப்பியுள்ளேன், அவர் இங்கேயே பதில் அளிப்பார்.",
    },
    "escalated_tank_mix": {
        "en": "Mixing two products in one tank is never advised without an expert. I have sent your question to an expert, who will reply here.",
        "hi": "दो दवाओं को एक टंकी में मिलाने की सलाह विशेषज्ञ के बिना नहीं दी जाती। आपका सवाल विशेषज्ञ (expert) को भेज दिया है, वे यहीं जवाब देंगे।",
        "mr": "दोन औषधे एका टाकीत मिसळण्याचा सल्ला तज्ज्ञाशिवाय दिला जात नाही. तुमचा प्रश्न तज्ज्ञाकडे (expert) पाठवला आहे, ते येथेच उत्तर देतील.",
        "te": "రెండు మందులను ఒకే ట్యాంక్‌లో కలపడం నిపుణుడి సలహా లేకుండా సూచించబడదు. మీ ప్రశ్నను నిపుణుడికి (expert) పంపాను, వారు ఇక్కడే సమాధానం ఇస్తారు.",
        "ta": "இரண்டு மருந்துகளை ஒரே தொட்டியில் கலப்பது நிபுணர் இல்லாமல் பரிந்துரைக்கப்படாது. உங்கள் கேள்வியை நிபுணருக்கு (expert) அனுப்பியுள்ளேன், அவர் இங்கேயே பதில் அளிப்பார்.",
    },
    "escalated_unlisted_pair": {
        "en": "{chemical} is not listed for {crop}, so I cannot recommend it. I have sent your question to an expert, who will reply here.",
        "hi": "{chemical} {crop} के लिए सूचीबद्ध नहीं है, इसलिए मैं इसकी सलाह नहीं दे सकता। आपका सवाल विशेषज्ञ (expert) को भेज दिया है, वे यहीं जवाब देंगे।",
        "mr": "{chemical} हे {crop} साठी सूचीत नाही, म्हणून मी त्याची शिफारस करू शकत नाही. तुमचा प्रश्न तज्ज्ञाकडे (expert) पाठवला आहे, ते येथेच उत्तर देतील.",
        "te": "{chemical} {crop} కోసం జాబితాలో లేదు, కాబట్టి నేను సూచించలేను. మీ ప్రశ్నను నిపుణుడికి (expert) పంపాను, వారు ఇక్కడే సమాధానం ఇస్తారు.",
        "ta": "{chemical} {crop} பயிருக்குப் பட்டியலில் இல்லை, எனவே பரிந்துரைக்க முடியாது. உங்கள் கேள்வியை நிபுணருக்கு (expert) அனுப்பியுள்ளேன், அவர் இங்கேயே பதில் அளிப்பார்.",
    },
    "escalated_unlisted_product": {
        "en": "This product is not on the cooperative's checked list, so I cannot advise on it or its dose. I have sent your question to an expert, who will reply here.",
        "hi": "यह दवा सहकारी संस्था की जाँची गई सूची में नहीं है, इसलिए मैं इसके या इसकी मात्रा के बारे में सलाह नहीं दे सकता। आपका सवाल विशेषज्ञ (expert) को भेज दिया है, वे यहीं जवाब देंगे।",
        "mr": "हे औषध सहकारी संस्थेच्या तपासलेल्या यादीत नाही, म्हणून मी त्याबद्दल किंवा त्याच्या मात्रेबद्दल सल्ला देऊ शकत नाही. तुमचा प्रश्न तज्ज्ञाकडे (expert) पाठवला आहे, ते येथेच उत्तर देतील.",
        "te": "ఈ మందు సహకార సంఘం తనిఖీ చేసిన జాబితాలో లేదు, కాబట్టి దాని గురించి లేదా దాని మోతాదు గురించి సలహా ఇవ్వలేను. మీ ప్రశ్నను నిపుణుడికి (expert) పంపాను, వారు ఇక్కడే సమాధానం ఇస్తారు.",
        "ta": "இந்த மருந்து கூட்டுறவின் சரிபார்க்கப்பட்ட பட்டியலில் இல்லை, எனவே அதைப் பற்றியோ அதன் அளவைப் பற்றியோ ஆலோசனை கூற முடியாது. உங்கள் கேள்வியை நிபுணருக்கு (expert) அனுப்பியுள்ளேன், அவர் இங்கேயே பதில் அளிப்பார்.",
    },
    "ticket_created": {
        "en": "Ticket number: {ticket_id}.",
        "hi": "टिकट नंबर: {ticket_id}।",
        "mr": "तिकीट क्रमांक: {ticket_id}.",
        "te": "టికెట్ సంఖ్య: {ticket_id}.",
        "ta": "டிக்கெட் எண்: {ticket_id}.",
    },
    "retake_photo_dark": {
        "en": "The photo is too dark. Please retake it in good light, with the leaf filling the frame.",
        "hi": "फोटो बहुत अंधेरी है। कृपया अच्छी रोशनी (light) में दोबारा फोटो लें (retake), पत्ती पूरी फ्रेम में हो।",
        "mr": "फोटो खूप अंधारा आहे. कृपया चांगल्या प्रकाशात (light) पुन्हा फोटो काढा (retake), पान पूर्ण फ्रेममध्ये असू द्या.",
        "te": "ఫోటో చాలా చీకటిగా ఉంది. దయచేసి మంచి వెలుతురులో (light) మళ్లీ ఫోటో తీయండి (retake), ఆకు ఫ్రేమ్ నిండా ఉండాలి.",
        "ta": "புகைப்படம் மிகவும் இருட்டாக உள்ளது. நல்ல வெளிச்சத்தில் (light) மீண்டும் எடுங்கள் (retake), இலை முழு சட்டத்திலும் இருக்கட்டும்.",
    },
    "retake_photo_blurry": {
        "en": "The photo is blurry. Please hold the phone steady and retake a clear, sharp photo.",
        "hi": "फोटो धुंधली है। कृपया फोन स्थिर रखकर साफ़ (clear) फोटो दोबारा लें (retake)।",
        "mr": "फोटो धूसर आहे. कृपया फोन स्थिर धरून स्पष्ट (clear) फोटो पुन्हा काढा (retake).",
        "te": "ఫోటో అస్పష్టంగా ఉంది. దయచేసి ఫోన్ కదలకుండా పట్టుకుని స్పష్టమైన (clear) ఫోటో మళ్లీ తీయండి (retake).",
        "ta": "புகைப்படம் மங்கலாக உள்ளது. தொலைபேசியை அசையாமல் பிடித்து தெளிவான (clear) புகைப்படத்தை மீண்டும் எடுங்கள் (retake).",
    },
    "needs_repeat_audio": {
        "en": "I could not hear that clearly. Please say it again, or type your question.",
        "hi": "मैं ठीक से सुन नहीं पाया। कृपया फिर से बोलें, या अपना सवाल लिखें।",
        "mr": "मला नीट ऐकू आले नाही. कृपया पुन्हा बोला, किंवा तुमचा प्रश्न लिहा.",
        "te": "నాకు స్పష్టంగా వినిపించలేదు. దయచేసి మళ్లీ చెప్పండి, లేదా మీ ప్రశ్నను టైప్ చేయండి.",
        "ta": "எனக்குத் தெளிவாகக் கேட்கவில்லை. தயவுசெய்து மீண்டும் சொல்லுங்கள், அல்லது உங்கள் கேள்வியைத் தட்டச்சு செய்யுங்கள்.",
    },
    "note_stale": {
        "en": "Note: this price is old (stale, last updated {date}); check at the mandi before selling.",
        "hi": "ध्यान दें: यह भाव पुराना है (stale, आखिरी अपडेट {date}); बेचने से पहले मंडी में पता करें।",
        "mr": "लक्षात घ्या: हा भाव जुना आहे (stale, शेवटचा बदल {date}); विकण्यापूर्वी बाजारात खात्री करा.",
        "te": "గమనిక: ఈ ధర పాతది (stale, చివరి నవీకరణ {date}); అమ్మే ముందు మార్కెట్‌లో తెలుసుకోండి.",
        "ta": "குறிப்பு: இந்த விலை பழையது (stale, கடைசியாக {date}); விற்பதற்கு முன் சந்தையில் சரிபாருங்கள்.",
    },
    "note_no_guarantee": {
        "en": "No one can guarantee a future price; this is only the recent trend.",
        "hi": "भविष्य के भाव की कोई गारंटी नहीं दे सकता; यह केवल हाल का रुझान है।",
        "mr": "भविष्यातील भावाची कोणीही खात्री देऊ शकत नाही; हा फक्त अलीकडचा कल आहे.",
        "te": "భవిష్యత్ ధరకు ఎవరూ హామీ ఇవ్వలేరు; ఇది ఇటీవలి ధోరణి మాత్రమే.",
        "ta": "எதிர்கால விலைக்கு யாரும் உத்தரவாதம் தர முடியாது; இது சமீபத்திய போக்கு மட்டுமே.",
    },
    "note_booking": {
        "en": "I cannot confirm a booking or promise a payment. Your field officer can book the space for you.",
        "hi": "मैं बुकिंग पक्की नहीं कर सकता या भुगतान का वादा नहीं कर सकता। आपके फ़ील्ड ऑफ़िसर (field officer) बुकिंग करवा सकते हैं।",
        "mr": "मी बुकिंग निश्चित करू शकत नाही किंवा पैशांचे आश्वासन देऊ शकत नाही. तुमचे फील्ड ऑफिसर (field officer) बुकिंग करून देऊ शकतात.",
        "te": "నేను బుకింగ్ ఖరారు చేయలేను లేదా చెల్లింపుకు హామీ ఇవ్వలేను. మీ ఫీల్డ్ ఆఫీసర్ (field officer) బుక్ చేయగలరు.",
        "ta": "முன்பதிவை உறுதி செய்யவோ பணம் தருவதாக உறுதியளிக்கவோ என்னால் முடியாது. உங்கள் கள அலுவலர் (field officer) முன்பதிவு செய்து தருவார்.",
    },
}


class _Blank(dict):
    def __missing__(self, key: str) -> str:
        return ""


def render(key: str, language: str | None, **values) -> str:
    """Render a template in the reply language, falling back to English."""

    by_language = TEMPLATES[key]
    text = by_language.get(language or "en") or by_language["en"]
    return text.format_map(_Blank(values)).strip()
