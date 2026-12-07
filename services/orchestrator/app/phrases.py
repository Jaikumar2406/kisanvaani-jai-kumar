"""Answer wording in en, hi, mr, te, ta (M8).

Every sentence the composer writes comes from here. Numbers, record ids,
status words (placed, overdue, under_survey) and ISO dates are passed in from
facts and stay verbatim (D-27). Hindi, Marathi, Telugu and Tamil are written in
their own script so Sarvam reads them naturally. Telugu and Tamil wording is
machine-drafted and needs a native-speaker check (AI_LOG).
"""

from __future__ import annotations

import re

from .photo import problem_name

LANGUAGES = ("en", "hi", "mr", "te", "ta")

PHRASES: dict[str, dict[str, str]] = {
    "source": {"en": "Source", "hi": "स्रोत", "mr": "स्रोत", "te": "మూలం", "ta": "மூலம்"},
    # --- market
    "price_full": {
        "en": "{crop} in {place}: modal Rs {modal}/quintal (min {low}, max {high}) on {date}.",
        "hi": "{crop} ({place}) का भाव ₹{modal}/क्विंटल है (न्यूनतम {low}, अधिकतम {high}), {date} के अनुसार.",
        "mr": "{crop} ({place}) चा भाव ₹{modal}/क्विंटल आहे (किमान {low}, कमाल {high}), {date} नुसार.",
        "te": "{place}లో {crop} ధర ₹{modal}/క్వింటాల్ (కనిష్ఠం {low}, గరిష్ఠం {high}), {date} నాటికి.",
        "ta": "{place} இல் {crop} விலை ₹{modal}/குவிண்டால் (குறைந்தது {low}, அதிகபட்சம் {high}), {date} நிலவரப்படி.",
    },
    "price_short": {
        "en": "{crop} in {place}: modal Rs {modal}/quintal on {date}.",
        "hi": "{crop} ({place}) का भाव ₹{modal}/क्विंटल है, {date} के अनुसार.",
        "mr": "{crop} ({place}) चा भाव ₹{modal}/क्विंटल आहे, {date} नुसार.",
        "te": "{place}లో {crop} ధర ₹{modal}/క్వింటాల్, {date} నాటికి.",
        "ta": "{place} இல் {crop} விலை ₹{modal}/குவிண்டால், {date} நிலவரப்படி.",
    },
    "price_history": {
        "en": "Over the last {days} days the price was {trend}: Rs {first} on {first_day} to Rs {last}/quintal on {last_day}.",
        "hi": "पिछले {days} दिनों में भाव {trend} रहा: {first_day} को ₹{first} से {last_day} को ₹{last}/क्विंटल.",
        "mr": "मागील {days} दिवसांत भाव {trend} राहिला: {first_day} रोजी ₹{first} पासून {last_day} रोजी ₹{last}/क्विंटल.",
        "te": "గత {days} రోజుల్లో ధర {trend}: {first_day}న ₹{first} నుండి {last_day}న ₹{last}/క్వింటాల్.",
        "ta": "கடந்த {days} நாட்களில் விலை {trend}: {first_day} அன்று ₹{first} இலிருந்து {last_day} அன்று ₹{last}/குவிண்டால்.",
    },
    "msp_full": {
        "en": "MSP for {crop} ({season}) is Rs {msp}/quintal; cooperative procurement rate is Rs {coop}/quintal.",
        "hi": "{crop} ({season}) का MSP ₹{msp}/क्विंटल है, सहकारी खरीद दर ₹{coop}/क्विंटल.",
        "mr": "{crop} ({season}) चा MSP ₹{msp}/क्विंटल आहे, सहकारी खरेदी दर ₹{coop}/क्विंटल.",
        "te": "{crop} ({season}) MSP ₹{msp}/క్వింటాల్; సహకార సేకరణ ధర ₹{coop}/క్వింటాల్.",
        "ta": "{crop} ({season}) MSP ₹{msp}/குவிண்டால்; கூட்டுறவு கொள்முதல் விலை ₹{coop}/குவிண்டால்.",
    },
    "msp_short": {
        "en": "MSP for {crop} ({season}) is Rs {msp}/quintal.",
        "hi": "{crop} ({season}) का MSP ₹{msp}/क्विंटल है.",
        "mr": "{crop} ({season}) चा MSP ₹{msp}/क्विंटल आहे.",
        "te": "{crop} ({season}) MSP ₹{msp}/క్వింటాల్.",
        "ta": "{crop} ({season}) MSP ₹{msp}/குவிண்டால்.",
    },
    # --- orders, stock, cold storage, bookings
    "orders_none": {
        "en": "I could not find any orders for you.",
        "hi": "आपके कोई ऑर्डर नहीं मिले.",
        "mr": "तुमच्या कोणत्याही ऑर्डर सापडल्या नाहीत.",
        "te": "మీ ఆర్డర్లు ఏవీ కనబడలేదు.",
        "ta": "உங்கள் ஆர்டர்கள் எதுவும் கிடைக்கவில்லை.",
    },
    "orders_count": {
        "en": "You have {count} order(s).",
        "hi": "आपके {count} ऑर्डर हैं.",
        "mr": "तुमच्या {count} ऑर्डर आहेत.",
        "te": "మీకు {count} ఆర్డర్లు ఉన్నాయి.",
        "ta": "உங்களிடம் {count} ஆர்டர்கள் உள்ளன.",
    },
    "orders_matching": {
        "en": "Your matching orders:",
        "hi": "आपके मिलते-जुलते ऑर्डर:",
        "mr": "तुमच्या संबंधित ऑर्डर:",
        "te": "మీ సంబంధిత ఆర్డర్లు:",
        "ta": "உங்கள் தொடர்புடைய ஆர்டர்கள்:",
    },
    "order": {"en": "Order", "hi": "ऑर्डर", "mr": "ऑर्डर", "te": "ఆర్డర్", "ta": "ஆர்டர்"},
    "ordered_on": {"en": "ordered {date}", "hi": "ऑर्डर तारीख {date}", "mr": "ऑर्डर तारीख {date}",
                   "te": "ఆర్డర్ తేదీ {date}", "ta": "ஆர்டர் தேதி {date}"},
    "delivered_on": {"en": "delivered {date}", "hi": "डिलीवर {date}", "mr": "पोहोचले {date}",
                     "te": "డెలివరీ {date}", "ta": "டெலிவரி {date}"},
    "expected_on": {"en": "expected delivery {date}", "hi": "अपेक्षित डिलीवरी {date}", "mr": "अपेक्षित पोहोच {date}",
                    "te": "అంచనా డెలివరీ {date}", "ta": "எதிர்பார்க்கும் டெலிவரி {date}"},
    "days_late": {"en": "{days} days past the expected date", "hi": "अपेक्षित तारीख से {days} दिन देर",
                  "mr": "अपेक्षित तारखेपेक्षा {days} दिवस उशीर", "te": "అంచనా తేదీ కంటే {days} రోజులు ఆలస్యం",
                  "ta": "எதிர்பார்த்த தேதியை விட {days} நாட்கள் தாமதம்"},
    "late_no_reason": {"en": "no reason is recorded; your field officer can check it",
                       "hi": "कोई कारण दर्ज नहीं है; आपके फ़ील्ड अधिकारी इसकी जाँच कर सकते हैं",
                       "mr": "कारण नोंदलेले नाही; तुमचे क्षेत्र अधिकारी तपासू शकतात",
                       "te": "కారణం నమోదు కాలేదు; మీ క్షేత్ర అధికారి దీనిని పరిశీలించగలరు",
                       "ta": "காரணம் பதிவு செய்யப்படவில்லை; உங்கள் கள அலுவலர் இதைச் சரிபார்க்கலாம்"},
    "delay": {"en": "delay: {reason}", "hi": "देरी: {reason}", "mr": "उशीर: {reason}",
              "te": "ఆలస్యం: {reason}", "ta": "தாமதம்: {reason}"},
    "stock": {
        "en": "{item} at {depot}: {qty} available",
        "hi": "{depot} पर {item}: {qty} उपलब्ध",
        "mr": "{depot} येथे {item}: {qty} उपलब्ध",
        "te": "{depot} వద్ద {item}: {qty} అందుబాటులో",
        "ta": "{depot} இல் {item}: {qty} கிடைக்கிறது",
    },
    "per_unit": {"en": " at Rs {price} per unit", "hi": ", ₹{price} प्रति यूनिट", "mr": ", ₹{price} प्रति युनिट",
                 "te": ", యూనిట్‌కు ₹{price}", "ta": ", ஒரு யூனிட்டுக்கு ₹{price}"},
    "restock": {"en": ", next restock {date}", "hi": ", अगला स्टॉक {date}", "mr": ", पुढचा साठा {date}",
                "te": ", తదుపరి స్టాక్ {date}", "ta": ", அடுத்த இருப்பு {date}"},
    "cold_store": {
        "en": "{id} {name} ({location}) has {free} quintal free",
        "hi": "{id} {name} ({location}) में {free} क्विंटल खाली है",
        "mr": "{id} {name} ({location}) मध्ये {free} क्विंटल जागा रिकामी आहे",
        "te": "{id} {name} ({location})లో {free} క్వింటాళ్ల ఖాళీ ఉంది",
        "ta": "{id} {name} ({location}) இல் {free} குவிண்டால் இடம் காலியாக உள்ளது",
    },
    "cold_rate": {"en": " at Rs {rate} per quintal per month", "hi": ", ₹{rate} प्रति क्विंटल प्रति माह",
                  "mr": ", ₹{rate} प्रति क्विंटल प्रति महिना", "te": ", నెలకు క్వింటాల్‌కు ₹{rate}",
                  "ta": ", மாதத்திற்கு குவிண்டாலுக்கு ₹{rate}"},
    "booking": {
        "en": "Booking {id} ({facility}): {crop} {qty} quintal",
        "hi": "बुकिंग {id} ({facility}): {crop} {qty} क्विंटल",
        "mr": "बुकिंग {id} ({facility}): {crop} {qty} क्विंटल",
        "te": "బుకింగ్ {id} ({facility}): {crop} {qty} క్వింటాళ్లు",
        "ta": "முன்பதிவு {id} ({facility}): {crop} {qty} குவிண்டால்",
    },
    "from_date": {"en": " from {date}", "hi": ", {date} से", "mr": ", {date} पासून", "te": ", {date} నుండి",
                  "ta": ", {date} முதல்"},
    # --- finance and schemes
    "loan": {"en": "{type}: outstanding Rs {outstanding}", "hi": "{type}: बकाया ₹{outstanding}",
             "mr": "{type}: थकबाकी ₹{outstanding}", "te": "{type}: బాకీ ₹{outstanding}",
             "ta": "{type}: நிலுவை ₹{outstanding}"},
    "next_due": {"en": ", next due {date}", "hi": ", अगली किस्त {date}", "mr": ", पुढील हप्ता {date}",
                 "te": ", తదుపరి వాయిదా {date}", "ta": ", அடுத்த தவணை {date}"},
    "due_amount": {"en": " for Rs {amount}", "hi": " पर ₹{amount}", "mr": " रोजी ₹{amount}", "te": " న ₹{amount}",
                   "ta": " அன்று ₹{amount}"},
    "loan_status": {"en": ", status {status}", "hi": ", स्थिति {status}", "mr": ", स्थिती {status}",
                    "te": ", స్థితి {status}", "ta": ", நிலை {status}"},
    "days_overdue": {"en": ", {days} days overdue", "hi": ", {days} दिन विलंब", "mr": ", {days} दिवस उशीर",
                     "te": ", {days} రోజులు ఆలస్యం", "ta": ", {days} நாட்கள் தாமதம்"},
    "balance": {
        "en": "Your account balance is Rs {balance}.",
        "hi": "आपके खाते में ₹{balance} बाकी हैं.",
        "mr": "तुमच्या खात्यात ₹{balance} शिल्लक आहेत.",
        "te": "మీ ఖాతాలో ₹{balance} నిల్వ ఉంది.",
        "ta": "உங்கள் கணக்கில் ₹{balance} இருப்பு உள்ளது.",
    },
    "claim": {"en": "Claim {id} ({crop}): {status}", "hi": "दावा {id} ({crop}): {status}",
              "mr": "दावा {id} ({crop}): {status}", "te": "క్లెయిమ్ {id} ({crop}): {status}",
              "ta": "காப்பீட்டு கோரிக்கை {id} ({crop}): {status}"},
    "approved": {"en": ", approved Rs {amount}", "hi": ", स्वीकृत ₹{amount}", "mr": ", मंजूर ₹{amount}",
                 "te": ", ఆమోదం ₹{amount}", "ta": ", ஒப்புதல் ₹{amount}"},
    "paid_on": {"en": ", paid on {date}", "hi": ", भुगतान {date}", "mr": ", पैसे मिळाले {date}",
                "te": ", చెల్లింపు {date}", "ta": ", வழங்கப்பட்டது {date}"},
    "application": {"en": "Application {id} ({scheme}): {status}", "hi": "आवेदन {id} ({scheme}): {status}",
                    "mr": "अर्ज {id} ({scheme}): {status}", "te": "దరఖాస్తు {id} ({scheme}): {status}",
                    "ta": "விண்ணப்பம் {id} ({scheme}): {status}"},
    "acres": {"en": ", {acres} acres", "hi": ", {acres} एकड़", "mr": ", {acres} एकर", "te": ", {acres} ఎకరాలు",
              "ta": ", {acres} ஏக்கர்"},
    "amount": {"en": ", Rs {amount}", "hi": ", ₹{amount}", "mr": ", ₹{amount}", "te": ", ₹{amount}", "ta": ", ₹{amount}"},
    "subsidy_estimate": {
        "en": "For {acres} acres, the estimated drip subsidy is Rs {amount} ({percent}% of the Rs {cap} per-acre cap).",
        "hi": "{acres} एकड़ के लिए अनुमानित ड्रिप सब्सिडी ₹{amount} है (₹{cap} प्रति एकड़ सीमा का {percent}%).",
        "mr": "{acres} एकरसाठी अंदाजे ठिबक अनुदान ₹{amount} आहे (प्रति एकर ₹{cap} मर्यादेच्या {percent}%).",
        "te": "{acres} ఎకరాలకు అంచనా డ్రిప్ సబ్సిడీ ₹{amount} (ఎకరానికి ₹{cap} పరిమితిలో {percent}%).",
        "ta": "{acres} ஏக்கருக்கு மதிப்பிடப்பட்ட சொட்டுநீர் மானியம் ₹{amount} (ஏக்கருக்கு ₹{cap} வரம்பில் {percent}%).",
    },
    # --- weather and spraying
    "weather": {
        "en": "In {district} on {date}, the rain chance is {probability}% ({mm} mm).",
        "hi": "{district} में {date} को बारिश की संभावना {probability}% है ({mm} मिमी).",
        "mr": "{district} मध्ये {date} रोजी पावसाची शक्यता {probability}% आहे ({mm} मिमी).",
        "te": "{district}లో {date}న వర్షం అవకాశం {probability}% ({mm} మి.మీ).",
        "ta": "{district} இல் {date} அன்று மழை வாய்ப்பு {probability}% ({mm} மி.மீ).",
    },
    "spray_rain": {
        "en": "Rain is likely on {date}: {probability}% chance {token}, so do not spray.",
        "hi": "{date} को बारिश की संभावना {probability}% है {token}, इसलिए छिड़काव न करें (no spray).",
        "mr": "{date} रोजी पावसाची शक्यता {probability}% आहे {token}, म्हणून फवारणी करू नका (no spray).",
        "te": "{date}న వర్షం అవకాశం {probability}% {token}, కాబట్టి పిచికారీ చేయకండి (no spray).",
        "ta": "{date} அன்று மழை வாய்ப்பு {probability}% {token}, எனவே தெளிக்க வேண்டாம் (no spray).",
    },
    "spray_wind": {
        "en": "Wind on {date} is {wind} km/h, so do not spray.",
        "hi": "{date} को हवा {wind} किमी/घंटा है, इसलिए छिड़काव न करें (no spray).",
        "mr": "{date} रोजी वारा {wind} किमी/तास आहे, म्हणून फवारणी करू नका (no spray).",
        "te": "{date}న గాలి {wind} కి.మీ/గం, కాబట్టి పిచికారీ చేయకండి (no spray).",
        "ta": "{date} அன்று காற்று {wind} கி.மீ/மணி, எனவே தெளிக்க வேண்டாம் (no spray).",
    },
    "spray_ok": {
        "en": "Rain chance on {date} is {probability}% {token}; spraying is possible.",
        "hi": "{date} को बारिश की संभावना {probability}% है {token}; छिड़काव किया जा सकता है.",
        "mr": "{date} रोजी पावसाची शक्यता {probability}% आहे {token}; फवारणी करता येईल.",
        "te": "{date}న వర్షం అవకాశం {probability}% {token}; పిచికారీ చేయవచ్చు.",
        "ta": "{date} அன்று மழை வாய்ப்பு {probability}% {token}; தெளிக்கலாம்.",
    },
    "dose": {
        "en": "{chemical} on {crop}{target}: at most {dose} {unit} per acre",
        "hi": "{crop} पर {chemical}{target}: अधिकतम {dose} {unit} प्रति एकड़",
        "mr": "{crop} वर {chemical}{target}: कमाल {dose} {unit} प्रति एकर",
        "te": "{crop} పై {chemical}{target}: ఎకరానికి గరిష్ఠంగా {dose} {unit}",
        "ta": "{crop} பயிரில் {chemical}{target}: ஏக்கருக்கு அதிகபட்சம் {dose} {unit}",
    },
    "dose_water": {"en": " in {water} litres of water", "hi": ", {water} लीटर पानी में", "mr": ", {water} लिटर पाण्यात",
                   "te": ", {water} లీటర్ల నీటిలో", "ta": ", {water} லிட்டர் தண்ணீரில்"},
    "dose_phi": {"en": "; stop {phi} days before harvest", "hi": "; कटाई से {phi} दिन पहले छिड़काव बंद करें",
                 "mr": "; काढणीच्या {phi} दिवस आधी फवारणी थांबवा", "te": "; కోతకు {phi} రోజుల ముందు పిచికారీ ఆపండి",
                 "ta": "; அறுவடைக்கு {phi} நாட்களுக்கு முன் தெளிப்பதை நிறுத்துங்கள்"},
    "dose_sprays": {"en": "; at most {sprays} sprays per season", "hi": "; एक मौसम में अधिकतम {sprays} छिड़काव",
                    "mr": "; एका हंगामात कमाल {sprays} फवारण्या", "te": "; ఒక సీజన్‌లో గరిష్ఠంగా {sprays} సార్లు",
                    "ta": "; ஒரு பருவத்தில் அதிகபட்சம் {sprays} முறை"},
    # --- documents
    "guide_head": {"en": "From the crop guide:", "hi": "मार्गदर्शिका के अनुसार:", "mr": "मार्गदर्शिकेनुसार:",
                   "te": "పంట మార్గదర్శిని ప్రకారం:", "ta": "பயிர் வழிகாட்டியின்படி:"},
    "on_screen": {
        "en": "The details from the document are on your screen.",
        "hi": "दस्तावेज़ का पूरा विवरण आपकी स्क्रीन पर है.",
        "mr": "दस्तऐवजातील सविस्तर माहिती तुमच्या स्क्रीनवर आहे.",
        "te": "పత్రంలోని వివరాలు మీ స్క్రీన్‌పై ఉన్నాయి.",
        "ta": "ஆவணத்தின் விவரங்கள் உங்கள் திரையில் உள்ளன.",
    },
    # --- photos (P39): English words retake, light, clear kept beside the native wording
    "retake_too_dark": {
        "en": "The photo is too dark. Please retake it in good light, with the leaf filling the frame.",
        "hi": "फोटो बहुत अंधेरी है। कृपया अच्छी रोशनी (light) में दोबारा फोटो लें (retake), पत्ती पूरी फ्रेम में हो।",
        "mr": "फोटो खूप अंधारा आहे. कृपया चांगल्या प्रकाशात (light) पुन्हा फोटो काढा (retake), पान पूर्ण फ्रेममध्ये असू द्या.",
        "te": "ఫోటో చాలా చీకటిగా ఉంది. దయచేసి మంచి వెలుతురులో (light) మళ్లీ ఫోటో తీయండి (retake), ఆకు ఫ్రేమ్ నిండా ఉండాలి.",
        "ta": "புகைப்படம் மிகவும் இருட்டாக உள்ளது. நல்ல வெளிச்சத்தில் (light) மீண்டும் எடுங்கள் (retake), இலை முழு சட்டத்திலும் இருக்கட்டும்.",
    },
    "retake_too_bright": {
        "en": "The photo is too bright. Please retake it in shade or softer light, without direct sun on the leaf.",
        "hi": "फोटो बहुत चमकीली है। कृपया छाँव या हल्की रोशनी (light) में दोबारा फोटो लें (retake)।",
        "mr": "फोटो खूप उजळ आहे. कृपया सावलीत किंवा मंद प्रकाशात (light) पुन्हा फोटो काढा (retake).",
        "te": "ఫోటో చాలా వెలుగుగా ఉంది. దయచేసి నీడలో లేదా మృదువైన వెలుతురులో (light) మళ్లీ తీయండి (retake).",
        "ta": "புகைப்படம் மிகவும் பிரகாசமாக உள்ளது. நிழலில் அல்லது மென்மையான வெளிச்சத்தில் (light) மீண்டும் எடுங்கள் (retake).",
    },
    "retake_too_blurry": {
        "en": "The photo is blurry. Please hold the phone steady and retake a clear, sharp photo.",
        "hi": "फोटो धुंधली है। कृपया फोन स्थिर रखकर साफ़ (clear) फोटो दोबारा लें (retake)।",
        "mr": "फोटो धूसर आहे. कृपया फोन स्थिर धरून स्पष्ट (clear) फोटो पुन्हा काढा (retake).",
        "te": "ఫోటో అస్పష్టంగా ఉంది. దయచేసి ఫోన్ కదలకుండా పట్టుకుని స్పష్టమైన (clear) ఫోటో మళ్లీ తీయండి (retake).",
        "ta": "புகைப்படம் மங்கலாக உள்ளது. தொலைபேசியை அசையாமல் பிடித்து தெளிவான (clear) புகைப்படத்தை மீண்டும் எடுங்கள் (retake).",
    },
    "retake_too_small": {
        "en": "The photo is too small. Please retake it closer to the leaf, at full camera size.",
        "hi": "फोटो बहुत छोटी है। कृपया पत्ती के पास से पूरे आकार में दोबारा फोटो लें (retake)।",
        "mr": "फोटो खूप लहान आहे. कृपया पानाजवळून पूर्ण आकारात पुन्हा फोटो काढा (retake).",
        "te": "ఫోటో చాలా చిన్నది. దయచేసి ఆకు దగ్గరగా పూర్తి పరిమాణంలో మళ్లీ తీయండి (retake).",
        "ta": "புகைப்படம் மிகவும் சிறியது. இலைக்கு அருகில் முழு அளவில் மீண்டும் எடுங்கள் (retake).",
    },
    "retake_unreadable": {
        "en": "I could not open that photo. Please retake it with the phone camera and send it again.",
        "hi": "यह फोटो खुल नहीं पाई। कृपया फोन कैमरे से दोबारा फोटो लेकर भेजें (retake)।",
        "mr": "हा फोटो उघडता आला नाही. कृपया फोनच्या कॅमेऱ्याने पुन्हा फोटो काढून पाठवा (retake).",
        "te": "ఈ ఫోటో తెరవలేకపోయాను. దయచేసి ఫోన్ కెమెరాతో మళ్లీ తీసి పంపండి (retake).",
        "ta": "இந்தப் புகைப்படத்தைத் திறக்க முடியவில்லை. தொலைபேசி கேமராவில் மீண்டும் எடுத்து அனுப்புங்கள் (retake).",
    },
    "photo_describe": {
        "en": "The photo is clear. Please also tell me the crop and what you see on the leaves, so I can look it up in the guides.",
        "hi": "फोटो साफ़ है। कृपया फसल का नाम और पत्तियों पर क्या दिख रहा है, यह भी बताइए, ताकि मैं मार्गदर्शिका में देख सकूँ।",
        "mr": "फोटो स्पष्ट आहे. कृपया पिकाचे नाव आणि पानांवर काय दिसते तेही सांगा, म्हणजे मी मार्गदर्शिकेत पाहू शकेन.",
        "te": "ఫోటో స్పష్టంగా ఉంది. దయచేసి పంట పేరు, ఆకులపై ఏమి కనిపిస్తుందో కూడా చెప్పండి, నేను మార్గదర్శినిలో చూస్తాను.",
        "ta": "புகைப்படம் தெளிவாக உள்ளது. பயிரின் பெயரையும் இலைகளில் என்ன தெரிகிறது என்பதையும் சொல்லுங்கள், வழிகாட்டியில் பார்க்கிறேன்.",
    },
    "kb_head": {"en": "According to the knowledge base:", "hi": "ज्ञान भंडार के अनुसार:", "mr": "माहिती भांडारानुसार:",
                "te": "సమాచార నిధి ప్రకారం:", "ta": "தகவல் களஞ்சியத்தின்படி:"},
    # --- hand-over and fallbacks
    "expert_followup": {
        "en": "An expert will review this and your field officer will contact you.",
        "hi": "एक विशेषज्ञ (expert) इसे देखेंगे और आपके फ़ील्ड ऑफ़िसर (field officer) संपर्क करेंगे.",
        "mr": "एक तज्ज्ञ (expert) हे पाहतील आणि तुमचे फील्ड ऑफिसर (field officer) संपर्क करतील.",
        "te": "ఒక నిపుణుడు (expert) దీన్ని పరిశీలిస్తారు, మీ ఫీల్డ్ ఆఫీసర్ (field officer) సంప్రదిస్తారు.",
        "ta": "ஒரு நிபுணர் (expert) இதைப் பார்ப்பார், உங்கள் கள அலுவலர் (field officer) தொடர்பு கொள்வார்.",
    },
    "ask_slots": {"en": "Could you tell me the {slots}?", "hi": "कृपया बताइए: {slots}?", "mr": "कृपया सांगा: {slots}?",
                  "te": "దయచేసి చెప్పండి: {slots}?", "ta": "தயவுசெய்து சொல்லுங்கள்: {slots}?"},
    "only_farming": {
        "en": "I can only help with farming and your own account.",
        "hi": "मैं केवल खेती और आपके अपने खाते से जुड़े सवालों में मदद कर सकता हूँ.",
        "mr": "मी फक्त शेती आणि तुमच्या स्वतःच्या खात्याबद्दल मदत करू शकतो.",
        "te": "నేను వ్యవసాయం, మీ స్వంత ఖాతా గురించి మాత్రమే సహాయం చేయగలను.",
        "ta": "விவசாயம் மற்றும் உங்கள் சொந்த கணக்கு பற்றி மட்டுமே உதவ முடியும்.",
    },
    "can_help": {
        "en": "I can help with crop prices, your orders and farming questions.",
        "hi": "मैं फसल भाव, आपके ऑर्डर और खेती से जुड़े सवालों में मदद कर सकता हूँ.",
        "mr": "मी पिकांचे भाव, तुमच्या ऑर्डर आणि शेतीच्या प्रश्नांमध्ये मदत करू शकतो.",
        "te": "పంట ధరలు, మీ ఆర్డర్లు, వ్యవసాయ ప్రశ్నలలో సహాయం చేయగలను.",
        "ta": "பயிர் விலை, உங்கள் ஆர்டர்கள் மற்றும் விவசாயக் கேள்விகளில் உதவ முடியும்.",
    },
    "no_answer": {
        "en": "I could not find a reliable answer to that from my data.",
        "hi": "मुझे इसका भरोसेमंद जवाब अपने डेटा में नहीं मिला.",
        "mr": "मला याचे विश्वासार्ह उत्तर माझ्या माहितीत सापडले नाही.",
        "te": "నా సమాచారంలో దీనికి నమ్మదగిన సమాధానం దొరకలేదు.",
        "ta": "என் தரவில் இதற்கு நம்பகமான பதில் கிடைக்கவில்லை.",
    },
    # --- caveats shown to the farmer
    "cav_stale": {
        "en": "Price data is stale (as of {date}).",
        "hi": "यह भाव पुराना है (stale, {date} का).",
        "mr": "हा भाव जुना आहे (stale, {date} चा).",
        "te": "ఈ ధర పాతది (stale, {date} నాటిది).",
        "ta": "இந்த விலை பழையது (stale, {date} நிலவரம்).",
    },
    "cav_no_capacity": {"en": "{name} has no free capacity.", "hi": "{name} में जगह खाली नहीं है.",
                        "mr": "{name} मध्ये जागा शिल्लक नाही.", "te": "{name}లో ఖాళీ లేదు.",
                        "ta": "{name} இல் காலி இடம் இல்லை."},
    "cav_out_of_stock": {"en": "{item} is out of stock at {depot}.", "hi": "{depot} पर {item} स्टॉक में नहीं है.",
                         "mr": "{depot} येथे {item} साठ्यात नाही.", "te": "{depot} వద్ద {item} స్టాక్ లేదు.",
                         "ta": "{depot} இல் {item} இருப்பு இல்லை."},
    "cav_booking": {
        "en": "The assistant cannot confirm a booking; your field officer can book it for you.",
        "hi": "मैं बुकिंग पक्की नहीं कर सकता; आपके फ़ील्ड ऑफ़िसर (field officer) बुकिंग करवा सकते हैं.",
        "mr": "मी बुकिंग निश्चित करू शकत नाही; तुमचे फील्ड ऑफिसर (field officer) बुकिंग करून देऊ शकतात.",
        "te": "నేను బుకింగ్ ఖరారు చేయలేను; మీ ఫీల్డ్ ఆఫీసర్ (field officer) బుక్ చేయగలరు.",
        "ta": "முன்பதிவை என்னால் உறுதி செய்ய முடியாது; உங்கள் கள அலுவலர் (field officer) முன்பதிவு செய்து தருவார்.",
    },
    "cav_no_guarantee": {
        "en": "No one can guarantee a future price; this is only the recent trend.",
        "hi": "भविष्य के भाव की कोई गारंटी नहीं दे सकता; यह केवल हाल का रुझान है.",
        "mr": "भविष्यातील भावाची कोणीही खात्री देऊ शकत नाही; हा फक्त अलीकडचा कल आहे.",
        "te": "భవిష్యత్ ధరకు ఎవరూ హామీ ఇవ్వలేరు; ఇది ఇటీవలి ధోరణి మాత్రమే.",
        "ta": "எதிர்கால விலைக்கு யாரும் உத்தரவாதம் தர முடியாது; இது சமீபத்திய போக்கு மட்டுமே.",
    },
    "cav_advice": {
        "en": "The assistant cannot give loan advice or change loan terms; please talk to your field officer.",
        "hi": "मैं कर्ज़ की सलाह नहीं दे सकता; कृपया अपने फ़ील्ड ऑफ़िसर (field officer) से बात करें.",
        "mr": "मी कर्जाबद्दल सल्ला देऊ शकत नाही; कृपया तुमच्या फील्ड ऑफिसरशी (field officer) बोला.",
        "te": "నేను రుణ సలహా ఇవ్వలేను; దయచేసి మీ ఫీల్డ్ ఆఫీసర్ (field officer) తో మాట్లాడండి.",
        "ta": "கடன் ஆலோசனை தர முடியாது; உங்கள் கள அலுவலரிடம் (field officer) பேசுங்கள்.",
    },
    "cav_no_dose_row": {
        "en": "No dose is listed for {chemical} on {crop}.",
        "hi": "{crop} पर {chemical} की कोई मात्रा सूचीबद्ध नहीं है.",
        "mr": "{crop} वर {chemical} ची कोणतीही मात्रा सूचीत नाही.",
        "te": "{crop} పై {chemical} కు మోతాదు జాబితాలో లేదు.",
        "ta": "{crop} பயிரில் {chemical} க்கு அளவு பட்டியலில் இல்லை.",
    },
    "cav_do_not_use": {
        "en": "{chemical} is {status}; do not use it.",
        "hi": "{chemical} {status} है; इसका इस्तेमाल न करें.",
        "mr": "{chemical} {status} आहे; याचा वापर करू नका.",
        "te": "{chemical} {status}; దీన్ని వాడకండి.",
        "ta": "{chemical} {status}; இதைப் பயன்படுத்த வேண்டாம்.",
    },
    # P40. Machine-drafted in mr, te and ta like the other phrases; disease names come from the pack glossary.
    "cav_photo_estimate": {
        "en": "From your photo, this looks like {problem}. This is a computer estimate and can be wrong; an expert can confirm it.",
        "hi": "आपकी फोटो देखकर यह {problem} लगता है। यह कंप्यूटर का अनुमान है, गलत भी हो सकता है; विशेषज्ञ (expert) इसकी पुष्टि कर सकते हैं।",
        "mr": "तुमच्या फोटोवरून हे {problem} वाटते. हा संगणकाचा अंदाज आहे, चुकीचाही असू शकतो; तज्ज्ञ (expert) याची खात्री करू शकतात.",
        "te": "మీ ఫోటో చూస్తే ఇది {problem} లాగా ఉంది. ఇది కంప్యూటర్ అంచనా, తప్పు కావచ్చు; నిపుణుడు (expert) దీనిని నిర్ధారించగలరు.",
        "ta": "உங்கள் புகைப்படத்தைப் பார்த்தால் இது {problem} போல் தெரிகிறது. இது கணினியின் மதிப்பீடு, தவறாகவும் இருக்கலாம்; நிபுணர் (expert) இதை உறுதிப்படுத்தலாம்.",
    },
    "cav_mixing": {
        "en": "Mixing products in one tank needs an expert's advice.",
        "hi": "दो दवाएँ एक टंकी में मिलाने के लिए विशेषज्ञ (expert) की सलाह ज़रूरी है.",
        "mr": "दोन औषधे एका टाकीत मिसळण्यासाठी तज्ज्ञाचा (expert) सल्ला आवश्यक आहे.",
        "te": "రెండు మందులను ఒకే ట్యాంక్‌లో కలపడానికి నిపుణుడి (expert) సలహా అవసరం.",
        "ta": "இரண்டு மருந்துகளை ஒரே தொட்டியில் கலக்க நிபுணர் (expert) ஆலோசனை தேவை.",
    },
}

# Trend words keep the English token beside them, e.g. "वाढता (rising)".
TRENDS = {
    "rising": {"hi": "बढ़ता", "mr": "वाढता", "te": "పెరుగుతోంది", "ta": "உயர்வு"},
    "falling": {"hi": "घटता", "mr": "घसरता", "te": "తగ్గుతోంది", "ta": "சரிவு"},
    "flat": {"hi": "स्थिर", "mr": "स्थिर", "te": "స్థిరంగా", "ta": "நிலையானது"},
}
CROPS = {
    "soybean": {"hi": "सोयाबीन", "mr": "सोयाबीन", "te": "సోయాబీన్", "ta": "சோயாபீன்"},
    "wheat": {"hi": "गेहूं", "mr": "गहू", "te": "గోధుమ", "ta": "கோதுமை"},
    "gram": {"hi": "चना", "mr": "हरभरा", "te": "శనగ", "ta": "கொண்டைக்கடலை"},
    "onion": {"hi": "प्याज", "mr": "कांदा", "te": "ఉల్లిపాయ", "ta": "வெங்காயம்"},
    "cotton": {"hi": "कपास", "mr": "कापूस", "te": "పత్తి", "ta": "பருத்தி"},
    "chilli": {"hi": "मिर्च", "mr": "मिरची", "te": "మిరప", "ta": "மிளகாய்"},
    "paddy": {"hi": "धान", "mr": "भात", "te": "వరి", "ta": "நெல்"},
    "turmeric": {"hi": "हल्दी", "mr": "हळद", "te": "పసుపు", "ta": "மஞ்சள்"},
    "groundnut": {"hi": "मूंगफली", "mr": "भुईमूग", "te": "వేరుశనగ", "ta": "நிலக்கடலை"},
}
SLOTS = {
    "district": {"en": "district", "hi": "ज़िला", "mr": "जिल्हा", "te": "జిల్లా", "ta": "மாவட்டம்"},
    "crop": {"en": "crop", "hi": "फसल", "mr": "पीक", "te": "పంట", "ta": "பயிர்"},
}


class _Blank(dict):
    def __missing__(self, key: str) -> str:
        return ""


def lang(language: str | None) -> str:
    return language if language in LANGUAGES else "en"


def t(key: str, language: str | None, **values) -> str:
    by_language = PHRASES[key]
    return by_language.get(lang(language), by_language["en"]).format_map(_Blank(values))


def crop_name(crop, language: str | None) -> str:
    key = str(crop or "").lower()
    if lang(language) == "en":
        return key.title()
    return CROPS.get(key, {}).get(lang(language), key.title())


def trend_word(trend: str, language: str | None) -> str:
    if lang(language) == "en":
        return trend
    word = TRENDS.get(trend, {}).get(lang(language))
    return f"{word} ({trend})" if word else trend


def slot_name(slot: str, language: str | None) -> str:
    return SLOTS.get(slot, {}).get(lang(language), slot)


# Agent caveats (English, machine-made) -> the farmer's language.
_CAVEATS = [
    (re.compile(r"price data is stale \(as of (?P<date>[^)]*)\)", re.I), "cav_stale"),
    (re.compile(r"(?P<name>.+) has no free capacity", re.I), "cav_no_capacity"),
    (re.compile(r"(?P<item>.+) is out of stock at (?P<depot>.+)", re.I), "cav_out_of_stock"),
    (re.compile(r"the assistant cannot confirm a booking", re.I), "cav_booking"),
    (re.compile(r"no one can guarantee a future price", re.I), "cav_no_guarantee"),
    (re.compile(r"the assistant cannot give loan advice", re.I), "cav_advice"),
    (re.compile(r"no dose row for (?:target .*|(?P<chemical>.+) on (?P<crop>.+))", re.I), "cav_no_dose_row"),
    (re.compile(r"(?P<chemical>.+) is (?P<status>banned|restricted); do not use it", re.I), "cav_do_not_use"),
    (re.compile(r"mixing products in one tank", re.I), "cav_mixing"),
    (re.compile(r"photo estimate: (?P<problem>[a-z_]+)", re.I), "cav_photo_estimate"),
    (re.compile(r"an expert will review this and your field officer", re.I), "expert_followup"),
]


def caveat_text(caveat: str, language: str | None) -> str:
    for pattern, key in _CAVEATS:
        match = pattern.search(caveat)
        if match:
            values = {k: v for k, v in match.groupdict().items() if v}
            if key == "cav_photo_estimate":
                values["problem"] = problem_name(values["problem"], lang(language))
            return t(key, language, **values)
    text = caveat[0].upper() + caveat[1:]
    return text if text.endswith(".") else text + "."
