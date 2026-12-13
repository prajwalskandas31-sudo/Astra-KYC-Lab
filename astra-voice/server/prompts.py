"""Agent lines in English, Hindi, Kannada, Tamil and Telugu, plus the languages in langs/
(Marathi, Bengali, Gujarati, Malayalam, Punjabi, Odia), merged in at the bottom.

Each Indic line has a native-script version (shown as a caption and spoken by a
native voice) and a romanised version. The romanised one is spoken by an
Indian-English voice when the browser has no voice for that language, so the
demo still sounds right on any machine with no keys set.

NATIVE REVIEW: the Hindi and Kannada lines were written by the team; the Tamil
and Telugu lines are new. None of the safety / consent / privacy lines have yet
been checked by a native speaker. `REVIEW` records that status, the staff
"Language review" page lists every line, and docs/LANGUAGE_REVIEW.md has the
sign-off sheet. Do not use a language on real customers until it is signed off.
"""

import re

LANGS = ("en", "hi", "kn", "ta", "te")
LANG_NAMES = {"en": "English", "hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu"}
SPEECH_LOCALES = {"en": "en-IN", "hi": "hi-IN", "kn": "kn-IN", "ta": "ta-IN", "te": "te-IN"}

# Which lines must be checked by a native speaker before going live.
SAFETY_KEYS = ("safety_notice", "privacy_notice", "consent_ask", "otp_ask", "helper_ask", "helper_noted", "stopped")
REVIEW = {
    "en": "source text",
    "hi": "pending native-speaker review",
    "kn": "pending native-speaker review",
    "ta": "pending native-speaker review (new)",
    "te": "pending native-speaker review (new)",
}

# key -> lang -> (native, roman). English uses the same text for both.
P: dict = {
    "greeting": {
        "en": ("Hello {name}, this is Astra, the voice assistant from {business}.",) * 2,
        "hi": ("नमस्ते {name} जी, मैं {business} की ओर से Astra बोल रही हूँ।",
               "Namaste {name} ji, main {business} ki or se Astra bol rahi hoon."),
        "kn": ("ನಮಸ್ಕಾರ {name} ಅವರೇ, ನಾನು {business} ಕಡೆಯಿಂದ Astra ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ.",
               "Namaskara {name} avare, naanu {business} kadeyinda Astra maatanaaduttiddene."),
        "ta": ("வணக்கம் {name} அவர்களே, நான் {business} சார்பில் Astra பேசுகிறேன்.",
               "Vanakkam {name} avargale, naan {business} saarbil Astra pesugiren."),
        "te": ("నమస్కారం {name} గారు, నేను {business} తరఫున Astra మాట్లాడుతున్నాను.",
               "Namaskaaram {name} gaaru, nenu {business} taraphuna Astra maatlaadutunnaanu."),
    },
    "safety_notice": {
        "en": ("For your safety: we will never ask for a bank OTP, PIN, password or full card number. "
               "The only code we ask for is the {business} call code we send during this call. "
               "You can hang up at any time and call us back on the number in our SMS, or ask for a person.",) * 2,
        "hi": ("आपकी सुरक्षा के लिए: हम आपसे कभी बैंक OTP, PIN, पासवर्ड या पूरा कार्ड नंबर नहीं माँगेंगे। "
               "हम सिर्फ़ वही {business} कॉल कोड पूछेंगे जो इसी कॉल के दौरान भेजा जाएगा। "
               "आप कभी भी कॉल काट सकते हैं और हमारे SMS वाले नंबर पर वापस कॉल कर सकते हैं, या किसी इंसान से बात करने को कह सकते हैं।",
               "Aapki suraksha ke liye: hum aapse kabhi bank OTP, PIN, password ya poora card number nahin maangenge. "
               "Hum sirf wahi {business} call code poochhenge jo isi call ke dauraan bheja jaayega. "
               "Aap kabhi bhi call kaat sakte hain aur hamare SMS wale number par wapas call kar sakte hain, ya kisi insaan se baat karne ko keh sakte hain."),
        "kn": ("ನಿಮ್ಮ ಸುರಕ್ಷತೆಗಾಗಿ: ನಾವು ನಿಮ್ಮ ಬ್ಯಾಂಕ್ OTP, PIN, ಪಾಸ್‌ವರ್ಡ್ ಅಥವಾ ಪೂರ್ಣ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ. "
               "ಈ ಕರೆಯ ಸಮಯದಲ್ಲಿ ನಾವು ಕಳುಹಿಸುವ {business} ಕರೆ ಕೋಡ್ ಅನ್ನು ಮಾತ್ರ ಕೇಳುತ್ತೇವೆ. "
               "ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಕರೆ ಕಡಿತಗೊಳಿಸಿ, ನಮ್ಮ SMS ನಲ್ಲಿರುವ ಸಂಖ್ಯೆಗೆ ಮರಳಿ ಕರೆ ಮಾಡಬಹುದು, ಅಥವಾ ವ್ಯಕ್ತಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಕೇಳಬಹುದು.",
               "Nimma surakshategaagi: naavu nimma bank OTP, PIN, password athava poorna card sankhyeyannu endigu keluvudilla. "
               "Ee kareya samayadalli naavu kaluhisuva {business} kare code annu maatra kelutteve. "
               "Neevu yaavaaga bekaadaru kare kaditagolisi, namma SMS nalliruva sankhyege marali kare maadabahudu, athava vyaktiyondige maatanaadalu kelabahudu."),
        "ta": ("உங்கள் பாதுகாப்புக்காக: வங்கி OTP, PIN, கடவுச்சொல் அல்லது முழு கார்டு எண்ணை நாங்கள் ஒருபோதும் கேட்க மாட்டோம். "
               "இந்த அழைப்பின் போது நாங்கள் அனுப்பும் {business} அழைப்புக் குறியீட்டை மட்டுமே கேட்போம். "
               "எப்போது வேண்டுமானாலும் அழைப்பைத் துண்டித்து, எங்கள் SMS-இல் உள்ள எண்ணுக்கு மீண்டும் அழைக்கலாம், அல்லது ஒரு நபரிடம் பேசக் கேட்கலாம்.",
               "Ungal paadhukaappukkaaga: vangi OTP, PIN, kadavuchol allathu muzhu card ennai naangal orupothum ketka maattom. "
               "Indha azhaippin pothu naangal anuppum {business} azhaippu kuriyeettai mattume ketpom. "
               "Eppothu vendumaanaalum azhaippai thundiththu, engal SMS-il ulla ennukku meendum azhaikkalaam, allathu oru nabaridam pesa ketkalaam."),
        "te": ("మీ భద్రత కోసం: మేము ఎప్పుడూ బ్యాంక్ OTP, PIN, పాస్‌వర్డ్ లేదా పూర్తి కార్డ్ నంబర్ అడగము. "
               "ఈ కాల్ సమయంలో మేము పంపే {business} కాల్ కోడ్ మాత్రమే అడుగుతాము. "
               "మీరు ఎప్పుడైనా కాల్ కట్ చేసి, మా SMS లోని నంబర్‌కు తిరిగి కాల్ చేయవచ్చు, లేదా ఒక వ్యక్తితో మాట్లాడాలని అడగవచ్చు.",
               "Mee bhadrata kosam: memu eppudoo bank OTP, PIN, password leda poorti card number adagamu. "
               "Ee call samayamlo memu pampe {business} call code maatrame adugutaamu. "
               "Meeru eppudainaa call cut chesi, maa SMS loni number ku tirigi call cheyavachchu, leda oka vyaktito maatlaadaalani adagavachchu."),
    },
    # DPDP Act 2023 notice: purpose, retention, grievance contact, right to stop.
    "privacy_notice": {
        "en": ("This call is recorded. Purpose: to confirm your KYC details for {business}. "
               "We keep the recording for {retention} days and then delete it. "
               "For complaints, contact our grievance officer at {grievance}. "
               "You can stop at any time by saying stop. You can also say slowly, or call me later.",) * 2,
        "hi": ("यह कॉल रिकॉर्ड की जा रही है। उद्देश्य: {business} के लिए आपकी KYC जानकारी की पुष्टि करना। "
               "हम रिकॉर्डिंग {retention} दिन तक रखते हैं, फिर उसे मिटा देते हैं। "
               "शिकायत के लिए हमारे शिकायत अधिकारी से {grievance} पर संपर्क करें। "
               "आप कभी भी 'बंद करो' कहकर कॉल रोक सकते हैं। आप 'धीरे बोलिए' या 'बाद में कॉल करो' भी कह सकते हैं।",
               "Yeh call record ki ja rahi hai. Uddeshya: {business} ke liye aapki KYC jaankari ki pushti karna. "
               "Hum recording {retention} din tak rakhte hain, phir use mita dete hain. "
               "Shikayat ke liye hamare shikayat adhikari se {grievance} par sampark karein. "
               "Aap kabhi bhi 'band karo' kehkar call rok sakte hain. Aap 'dheere boliye' ya 'baad mein call karo' bhi keh sakte hain."),
        "kn": ("ಈ ಕರೆಯನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ. ಉದ್ದೇಶ: {business} ಗಾಗಿ ನಿಮ್ಮ KYC ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸುವುದು. "
               "ನಾವು ರೆಕಾರ್ಡಿಂಗ್ ಅನ್ನು {retention} ದಿನಗಳವರೆಗೆ ಇಟ್ಟುಕೊಂಡು ನಂತರ ಅಳಿಸುತ್ತೇವೆ. "
               "ದೂರುಗಳಿಗಾಗಿ ನಮ್ಮ ಕುಂದುಕೊರತೆ ಅಧಿಕಾರಿಯನ್ನು {grievance} ನಲ್ಲಿ ಸಂಪರ್ಕಿಸಿ. "
               "ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ 'ನಿಲ್ಲಿಸಿ' ಎಂದು ಹೇಳಿ ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಬಹುದು. 'ನಿಧಾನವಾಗಿ' ಅಥವಾ 'ಆಮೇಲೆ ಕರೆ ಮಾಡಿ' ಎಂದೂ ಹೇಳಬಹುದು.",
               "Ee kareyannu record maadalaaguttide. Uddesha: {business} gaagi nimma KYC vivaragalannu dhrudheekarisuvudu. "
               "Naavu recording annu {retention} dinagalavarege ittukondu nantara alisutteve. "
               "Doorugaligaagi namma kundukorate adhikariyannu {grievance} nalli samparkisi. "
               "Neevu yaavaaga bekaadaru 'nillisi' endu heli kareyannu nillisabahudu. 'Nidhaanavaagi' athava 'aamele kare maadi' endoo helabahudu."),
        "ta": ("இந்த அழைப்பு பதிவு செய்யப்படுகிறது. நோக்கம்: {business} க்காக உங்கள் KYC விவரங்களை உறுதிப்படுத்துவது. "
               "பதிவை {retention} நாட்கள் வைத்திருந்து பின்னர் நீக்குவோம். "
               "புகார்களுக்கு எங்கள் குறைதீர் அலுவலரை {grievance} இல் தொடர்பு கொள்ளுங்கள். "
               "எப்போது வேண்டுமானாலும் 'நிறுத்துங்கள்' என்று சொல்லி அழைப்பை நிறுத்தலாம். 'மெதுவாக' அல்லது 'பிறகு அழையுங்கள்' என்றும் சொல்லலாம்.",
               "Indha azhaippu pathivu seyyappadugiradhu. Nokkam: {business} kkaaga ungal KYC vivarangalai urudhippaduththuvadhu. "
               "Pathivai {retention} naatkal vaiththirundhu pinnar neekkuvom. "
               "Pugaargalukku engal kuraitheer aluvalarai {grievance} il thodarbu kollungal. "
               "Eppothu vendumaanaalum 'nirutthungal' endru solli azhaippai niruththalaam. 'Medhuvaaga' allathu 'piragu azhaiyungal' endrum sollalaam."),
        "te": ("ఈ కాల్ రికార్డ్ చేయబడుతోంది. ఉద్దేశ్యం: {business} కోసం మీ KYC వివరాలను నిర్ధారించడం. "
               "రికార్డింగ్‌ను {retention} రోజులు ఉంచి, తర్వాత తొలగిస్తాము. "
               "ఫిర్యాదుల కోసం మా ఫిర్యాదుల అధికారిని {grievance} లో సంప్రదించండి. "
               "మీరు ఎప్పుడైనా 'ఆపండి' అని చెప్పి కాల్ ఆపవచ్చు. 'నెమ్మదిగా' లేదా 'తర్వాత కాల్ చేయండి' అని కూడా చెప్పవచ్చు.",
               "Ee call record cheyabadutondi. Uddeshyam: {business} kosam mee KYC vivaraalanu nirdhaarinchadam. "
               "Recording nu {retention} rojulu unchi, tarvaata tolagistaamu. "
               "Firyaadula kosam maa firyaadula adhikaarini {grievance} lo sampradinchandi. "
               "Meeru eppudainaa 'aapandi' ani cheppi call aapavachchu. 'Nemmadigaa' leda 'tarvaata call cheyandi' ani kooda cheppavachchu."),
    },
    "consent_ask": {
        "en": ("Do you agree to continue this recorded call? Please say yes or no.",) * 2,
        "hi": ("क्या आप इस रिकॉर्ड की जा रही कॉल को जारी रखने के लिए सहमत हैं? कृपया हाँ या ना बोलिए।",
               "Kya aap is record ki ja rahi call ko jaari rakhne ke liye sahmat hain? Kripya haan ya na boliye."),
        "kn": ("ಈ ರೆಕಾರ್ಡ್ ಆಗುತ್ತಿರುವ ಕರೆಯನ್ನು ಮುಂದುವರಿಸಲು ನೀವು ಒಪ್ಪುತ್ತೀರಾ? ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
               "Ee record aaguttiruva kareyannu munduvarisalu neevu opputteera? Dayavittu houdu athava illa endu heli."),
        "ta": ("பதிவு செய்யப்படும் இந்த அழைப்பைத் தொடர நீங்கள் ஒப்புக்கொள்கிறீர்களா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள்.",
               "Pathivu seyyappadum indha azhaippai thodara neengal oppukkolgireergalaa? Aamaam allathu illai endru sollungal."),
        "te": ("రికార్డ్ అవుతున్న ఈ కాల్‌ను కొనసాగించడానికి మీరు అంగీకరిస్తారా? దయచేసి అవును లేదా కాదు అని చెప్పండి.",
               "Record avutunna ee call nu konasaaginchadaaniki meeru angeekaristaaraa? Dayachesi avunu leda kaadu ani cheppandi."),
    },
    "helper_ask": {
        "en": ("We note it in your record if someone is helping you. Is anyone helping you on this call, such as a family member?",) * 2,
        "hi": ("अगर कोई आपकी मदद कर रहा है, तो हम उसे आपके रिकॉर्ड में लिखते हैं। क्या इस कॉल पर कोई आपकी मदद कर रहा है, जैसे परिवार का कोई सदस्य?",
               "Agar koi aapki madad kar raha hai, to hum use aapke record mein likhte hain. Kya is call par koi aapki madad kar raha hai, jaise parivaar ka koi sadasya?"),
        "kn": ("ಯಾರಾದರೂ ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತಿದ್ದರೆ, ನಾವು ಅದನ್ನು ನಿಮ್ಮ ದಾಖಲೆಯಲ್ಲಿ ಬರೆಯುತ್ತೇವೆ. ಈ ಕರೆಯಲ್ಲಿ ಯಾರಾದರೂ ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತಿದ್ದಾರಾ, ಉದಾಹರಣೆಗೆ ಕುಟುಂಬದವರು?",
               "Yaaraadaroo nimage sahaaya maaduttiddare, naavu adannu nimma daakhaleyalli bareyutteve. Ee kareyalli yaaraadaroo nimage sahaaya maaduttiddaaraa, udaaharanege kutumbadavaru?"),
        "ta": ("யாராவது உங்களுக்கு உதவினால், அதை உங்கள் பதிவில் குறித்துக்கொள்வோம். இந்த அழைப்பில் குடும்ப உறுப்பினர் போல யாராவது உங்களுக்கு உதவுகிறார்களா?",
               "Yaaraavadhu ungalukku udhavinaal, adhai ungal pathivil kuriththukkolvom. Indha azhaippil kudumba uruppinar pola yaaraavadhu ungalukku udhavugiraargalaa?"),
        "te": ("ఎవరైనా మీకు సహాయం చేస్తుంటే, దానిని మీ రికార్డులో నమోదు చేస్తాము. ఈ కాల్‌లో కుటుంబ సభ్యులు వంటి ఎవరైనా మీకు సహాయం చేస్తున్నారా?",
               "Evarainaa meeku sahaayam chestunte, daanini mee recordlo namodu chestaamu. Ee call lo kutumba sabhyulu vanti evarainaa meeku sahaayam chestunnaaraa?"),
    },
    "helper_noted": {
        "en": ("Thank you. The helper may stay on the call, but the answers must come from {name}. "
               "We will also send a code to {name}'s registered phone.",) * 2,
        "hi": ("धन्यवाद। मदद करने वाले कॉल पर रह सकते हैं, लेकिन जवाब {name} जी को ही देने होंगे। हम {name} जी के रजिस्टर्ड फ़ोन पर एक कोड भी भेजेंगे।",
               "Dhanyavaad. Madad karne waale call par reh sakte hain, lekin jawaab {name} ji ko hi dene honge. Hum {name} ji ke registered phone par ek code bhi bhejenge."),
        "kn": ("ಧನ್ಯವಾದಗಳು. ಸಹಾಯ ಮಾಡುವವರು ಕರೆಯಲ್ಲಿ ಇರಬಹುದು, ಆದರೆ ಉತ್ತರಗಳನ್ನು {name} ಅವರೇ ಕೊಡಬೇಕು. {name} ಅವರ ನೋಂದಾಯಿತ ಫೋನ್‌ಗೆ ಒಂದು ಕೋಡ್ ಕೂಡ ಕಳುಹಿಸುತ್ತೇವೆ.",
               "Dhanyavaadagalu. Sahaaya maaduvavaru kareyalli irabahudu, aadare uttaragalannu {name} avare kodabeku. {name} avara nondaayita phone ge ondu code kooda kaluhisutteve."),
        "ta": ("நன்றி. உதவுபவர் அழைப்பில் இருக்கலாம், ஆனால் பதில்களை {name} அவர்களே சொல்ல வேண்டும். {name} அவர்களின் பதிவு செய்த தொலைபேசிக்கு ஒரு குறியீட்டையும் அனுப்புவோம்.",
               "Nandri. Udhavubavar azhaippil irukkalaam, aanaal badhilgalai {name} avargale solla vendum. {name} avargalin pathivu seydha tholaipesikku oru kuriyeettaiyum anuppuvom."),
        "te": ("ధన్యవాదాలు. సహాయం చేసేవారు కాల్‌లో ఉండవచ్చు, కానీ సమాధానాలు {name} గారే చెప్పాలి. {name} గారి నమోదు చేసిన ఫోన్‌కు ఒక కోడ్ కూడా పంపుతాము.",
               "Dhanyavaadaalu. Sahaayam chesevaaru call lo undavachchu, kaanee samaadhaanaalu {name} gaare cheppaali. {name} gaari namodu chesina phone ku oka code kooda pamputaamu."),
    },
    "progress_start": {
        "en": ("A few quick checks now, about two minutes.",) * 2,
        "hi": ("अब कुछ छोटी जाँच हैं, लगभग दो मिनट लगेंगे।", "Ab kuch chhoti jaanch hain, lagbhag do minute lagenge."),
        "kn": ("ಈಗ ಕೆಲವು ಚಿಕ್ಕ ಪರಿಶೀಲನೆಗಳು, ಸುಮಾರು ಎರಡು ನಿಮಿಷ ಆಗುತ್ತದೆ.", "Eega kelavu chikka parisheelanegalu, sumaaru eradu nimisha aaguttade."),
        "ta": ("இப்போது சில சிறிய சரிபார்ப்புகள், சுமார் இரண்டு நிமிடங்கள் ஆகும்.", "Ippothu sila siriya saripaarppugal, sumaar irandu nimidangal aagum."),
        "te": ("ఇప్పుడు కొన్ని చిన్న తనిఖీలు, సుమారు రెండు నిమిషాలు పడుతుంది.", "Ippudu konni chinna tanikheelu, sumaaru rendu nimishaalu padutundi."),
    },
    "last_one": {
        "en": ("Last question.",) * 2,
        "hi": ("आख़िरी सवाल।", "Aakhiri sawaal."),
        "kn": ("ಕೊನೆಯ ಪ್ರಶ್ನೆ.", "Koneya prashne."),
        "ta": ("கடைசி கேள்வி.", "Kadaisi kelvi."),
        "te": ("చివరి ప్రశ్న.", "Chivari prashna."),
    },
    "yesno_only": {
        "en": ("Please just say yes, or no.",) * 2,
        "hi": ("कृपया सिर्फ़ हाँ या ना बोलिए।", "Kripya sirf haan ya na boliye."),
        "kn": ("ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಮಾತ್ರ ಹೇಳಿ.", "Dayavittu houdu athava illa endu maatra heli."),
        "ta": ("தயவுசெய்து ஆமாம் அல்லது இல்லை என்று மட்டும் சொல்லுங்கள்.", "Thayavuseydhu aamaam allathu illai endru mattum sollungal."),
        "te": ("దయచేసి అవును లేదా కాదు అని మాత్రమే చెప్పండి.", "Dayachesi avunu leda kaadu ani maatrame cheppandi."),
    },
    "refused": {
        "en": ("No problem, we will not continue. Thank you for your time. Goodbye.",) * 2,
        "hi": ("कोई बात नहीं, हम आगे नहीं बढ़ेंगे। आपके समय के लिए धन्यवाद। नमस्ते।",
               "Koi baat nahin, hum aage nahin badhenge. Aapke samay ke liye dhanyavaad. Namaste."),
        "kn": ("ಪರವಾಗಿಲ್ಲ, ನಾವು ಮುಂದುವರಿಸುವುದಿಲ್ಲ. ನಿಮ್ಮ ಸಮಯಕ್ಕೆ ಧನ್ಯವಾದಗಳು.",
               "Paravaagilla, naavu munduvarisuvudilla. Nimma samayakke dhanyavaadagalu."),
        "ta": ("பரவாயில்லை, நாங்கள் தொடர மாட்டோம். உங்கள் நேரத்திற்கு நன்றி. வணக்கம்.",
               "Paravaayillai, naangal thodara maattom. Ungal nerathirku nandri. Vanakkam."),
        "te": ("పర్వాలేదు, మేము కొనసాగించము. మీ సమయానికి ధన్యవాదాలు. నమస్కారం.",
               "Parvaaledu, memu konasaaginchamu. Mee samayaaniki dhanyavaadaalu. Namaskaaram."),
    },
    "stopped": {
        "en": ("Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye.",) * 2,
        "hi": ("ठीक है, मैंने कॉल रोक दी है। अब कुछ नहीं पूछा जाएगा। धन्यवाद, नमस्ते।",
               "Theek hai, maine call rok di hai. Ab kuch nahin poocha jaayega. Dhanyavaad, namaste."),
        "kn": ("ಸರಿ, ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಿದ್ದೇನೆ. ಇನ್ನೇನೂ ಕೇಳುವುದಿಲ್ಲ. ಧನ್ಯವಾದಗಳು.",
               "Sari, kareyannu nillisiddene. Innenoo keluvudilla. Dhanyavaadagalu."),
        "ta": ("சரி, அழைப்பை நிறுத்திவிட்டேன். இனி எதுவும் கேட்கப்படாது. நன்றி. வணக்கம்.",
               "Sari, azhaippai niruththivitten. Ini edhuvum ketkappadaadhu. Nandri. Vanakkam."),
        "te": ("సరే, కాల్ ఆపేశాను. ఇంకేమీ అడగను. ధన్యవాదాలు. నమస్కారం.",
               "Sare, call aapesaanu. Inkemee adaganu. Dhanyavaadaalu. Namaskaaram."),
    },
    "callback_ok": {
        "en": ("No problem. We will call you back later. Thank you. Goodbye.",) * 2,
        "hi": ("कोई बात नहीं। हम आपको बाद में फिर कॉल करेंगे। धन्यवाद, नमस्ते।",
               "Koi baat nahin. Hum aapko baad mein phir call karenge. Dhanyavaad, namaste."),
        "kn": ("ಪರವಾಗಿಲ್ಲ. ನಾವು ನಿಮಗೆ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇವೆ. ಧನ್ಯವಾದಗಳು.",
               "Paravaagilla. Naavu nimage nantara matte kare maadutteve. Dhanyavaadagalu."),
        "ta": ("பரவாயில்லை. பிறகு உங்களை மீண்டும் அழைக்கிறோம். நன்றி. வணக்கம்.",
               "Paravaayillai. Piragu ungalai meendum azhaikkirom. Nandri. Vanakkam."),
        "te": ("పర్వాలేదు. తర్వాత మీకు మళ్ళీ కాల్ చేస్తాము. ధన్యవాదాలు. నమస్కారం.",
               "Parvaaledu. Tarvaata meeku malli call chestaamu. Dhanyavaadaalu. Namaskaaram."),
    },
    "slower_ok": {
        "en": ("Sure, I will speak more slowly.",) * 2,
        "hi": ("ज़रूर, मैं धीरे बोलूँगी।", "Zaroor, main dheere bolungi."),
        "kn": ("ಖಂಡಿತ, ನಾನು ನಿಧಾನವಾಗಿ ಮಾತನಾಡುತ್ತೇನೆ.", "Khanditha, naanu nidhaanavaagi maatanaaduttene."),
        "ta": ("நிச்சயமாக, நான் மெதுவாகப் பேசுகிறேன்.", "Nichchayamaaga, naan medhuvaaga pesugiren."),
        "te": ("తప్పకుండా, నేను నెమ్మదిగా మాట్లాడతాను.", "Tappakundaa, nenu nemmadigaa maatlaadataanu."),
    },
    "thanks": {
        "en": ("Thank you.",) * 2,
        "hi": ("धन्यवाद।", "Dhanyavaad."),
        "kn": ("ಧನ್ಯವಾದಗಳು.", "Dhanyavaadagalu."),
        "ta": ("நன்றி.", "Nandri."),
        "te": ("ధన్యవాదాలు.", "Dhanyavaadaalu."),
    },
    # Branch-issued Astra ID (a 4-digit number given in person, never sent by SMS). NATIVE REVIEW: drafts.
    "astra_id_notice": {
        "en": ("If needed, we may also ask for your 4-digit Astra ID. Your branch gave it to you in person, on a slip or passbook stamp. We never send it by SMS, and it is not a bank OTP.",) * 2,
        "hi": ("ज़रूरत पड़ने पर हम आपकी 4 अंकों वाली Astra ID भी पूछ सकते हैं। यह आपकी शाखा ने आपको खुद, पर्ची या पासबुक की मुहर पर दी है। हम इसे कभी SMS से नहीं भेजते, और यह बैंक OTP नहीं है।", "Zaroorat padne par hum aapki 4 ankon wali Astra ID bhi poochh sakte hain. Yeh aapki shaakha ne aapko khud, parchi ya passbook ki muhar par di hai. Hum ise kabhi SMS se nahin bhejte, aur yeh bank OTP nahin hai."),
        "kn": ("ಅಗತ್ಯವಿದ್ದರೆ, ನಿಮ್ಮ 4 ಅಂಕಿಯ Astra ID ಅನ್ನೂ ಕೇಳಬಹುದು. ಅದನ್ನು ನಿಮ್ಮ ಶಾಖೆ ನಿಮಗೆ ನೇರವಾಗಿ, ಚೀಟಿ ಅಥವಾ ಪಾಸ್‌ಬುಕ್ ಮುದ್ರೆಯಲ್ಲಿ ನೀಡಿದೆ. ನಾವು ಅದನ್ನು ಎಂದಿಗೂ SMS ಮೂಲಕ ಕಳುಹಿಸುವುದಿಲ್ಲ, ಮತ್ತು ಅದು ಬ್ಯಾಂಕ್ OTP ಅಲ್ಲ.", "Agatyaviddare, nimma 4 ankiya Astra ID annoo kelabahudu. Adannu nimma shaakhe nimage neravaagi, cheeti athava passbook mudreyalli needide. Naavu adannu endigu SMS moolaka kaluhisuvudilla, mattu adu bank OTP alla."),
        "ta": ("தேவைப்பட்டால், உங்கள் 4 இலக்க Astra ID-யையும் கேட்கலாம். அதை உங்கள் கிளை நேரில், சீட்டு அல்லது பாஸ்புக் முத்திரையில் கொடுத்துள்ளது. நாங்கள் அதை ஒருபோதும் SMS மூலம் அனுப்ப மாட்டோம், அது வங்கி OTP அல்ல.", "Thevaippattaal, ungal 4 ilakka Astra ID-yaiyum ketkalaam. Adhai ungal kilai neril, seettu allathu passbook muththiraiyil koduththullathu. Naangal adhai orupothum SMS moolam anuppa maattom, adhu vangi OTP alla."),
        "te": ("అవసరమైతే, మీ 4 అంకెల Astra ID కూడా అడగవచ్చు. దాన్ని మీ శాఖ మీకు నేరుగా, చీటీ లేదా పాస్‌బుక్ ముద్రపై ఇచ్చింది. మేము దాన్ని ఎప్పుడూ SMS ద్వారా పంపము, అది బ్యాంక్ OTP కాదు.", "Avasaramaite, mee 4 ankela Astra ID kooda adagavachchu. Daanni mee shaakha meeku nerugaa, cheetee leda passbook mudrapai ichchindi. Memu daanni eppudoo SMS dvaaraa pampamu, adi bank OTP kaadu."),
    },
    "astra_id_ask": {
        "en": ("Please tell me your 4-digit Astra ID. It is on the slip or passbook stamp from your branch.",) * 2,
        "hi": ("कृपया अपनी 4 अंकों वाली Astra ID बताइए। यह आपकी शाखा की पर्ची या पासबुक की मुहर पर लिखी है।", "Kripya apni 4 ankon wali Astra ID bataiye. Yeh aapki shaakha ki parchi ya passbook ki muhar par likhi hai."),
        "kn": ("ದಯವಿಟ್ಟು ನಿಮ್ಮ 4 ಅಂಕಿಯ Astra ID ಹೇಳಿ. ಅದು ನಿಮ್ಮ ಶಾಖೆಯ ಚೀಟಿ ಅಥವಾ ಪಾಸ್‌ಬುಕ್ ಮುದ್ರೆಯಲ್ಲಿದೆ.", "Dayavittu nimma 4 ankiya Astra ID heli. Adu nimma shaakheya cheeti athava passbook mudreyallide."),
        "ta": ("தயவுசெய்து உங்கள் 4 இலக்க Astra ID-ஐச் சொல்லுங்கள். அது உங்கள் கிளையின் சீட்டு அல்லது பாஸ்புக் முத்திரையில் உள்ளது.", "Thayavuseithu ungal 4 ilakka Astra ID-ai sollungal. Adhu ungal kilaiyin seettu allathu passbook muththiraiyil ullathu."),
        "te": ("దయచేసి మీ 4 అంకెల Astra ID చెప్పండి. అది మీ శాఖ చీటీ లేదా పాస్‌బుక్ ముద్రపై ఉంది.", "Dayachesi mee 4 ankela Astra ID cheppandi. Adi mee shaakha cheetee leda passbook mudrapai undi."),
    },
    "astra_id_ask_extra": {
        "en": ("For extra safety, please also tell me your 4-digit Astra ID from your branch slip.",) * 2,
        "hi": ("अतिरिक्त सुरक्षा के लिए, कृपया अपनी शाखा की पर्ची वाली 4 अंकों की Astra ID भी बताइए।", "Atirikt suraksha ke liye, kripya apni shaakha ki parchi wali 4 ankon ki Astra ID bhi bataiye."),
        "kn": ("ಹೆಚ್ಚಿನ ಸುರಕ್ಷತೆಗಾಗಿ, ದಯವಿಟ್ಟು ನಿಮ್ಮ ಶಾಖೆಯ ಚೀಟಿಯಲ್ಲಿರುವ 4 ಅಂಕಿಯ Astra ID ಯನ್ನೂ ಹೇಳಿ.", "Hechchina surakshategaagi, dayavittu nimma shaakheya cheetiyalliruva 4 ankiya Astra ID yannoo heli."),
        "ta": ("கூடுதல் பாதுகாப்புக்காக, உங்கள் கிளைச் சீட்டில் உள்ள 4 இலக்க Astra ID-யையும் சொல்லுங்கள்.", "Kooduthal paadhukaappukkaaga, ungal kilai seettil ulla 4 ilakka Astra ID-yaiyum sollungal."),
        "te": ("అదనపు భద్రత కోసం, దయచేసి మీ శాఖ చీటీలోని 4 అంకెల Astra ID కూడా చెప్పండి.", "Adanapu bhadrata kosam, dayachesi mee shaakha cheeteeloni 4 ankela Astra ID kooda cheppandi."),
    },
    "astra_id_rephrase": {
        "en": ("Please say the 4 digits of your Astra ID, one by one.",) * 2,
        "hi": ("कृपया अपनी Astra ID के 4 अंक एक-एक करके बोलिए।", "Kripya apni Astra ID ke 4 ank ek-ek karke boliye."),
        "kn": ("ದಯವಿಟ್ಟು ನಿಮ್ಮ Astra ID ಯ 4 ಅಂಕಿಗಳನ್ನು ಒಂದೊಂದಾಗಿ ಹೇಳಿ.", "Dayavittu nimma Astra ID ya 4 ankigalannu ondondaagi heli."),
        "ta": ("உங்கள் Astra ID-யின் 4 இலக்கங்களை ஒவ்வொன்றாகச் சொல்லுங்கள்.", "Ungal Astra ID-yin 4 ilakkangalai ovvondraaga sollungal."),
        "te": ("దయచేసి మీ Astra ID లోని 4 అంకెలను ఒక్కొక్కటిగా చెప్పండి.", "Dayachesi mee Astra ID loni 4 ankelanu okkokkatigaa cheppandi."),
    },
    "astra_id_wrong": {
        "en": ("That Astra ID does not match our records. Please check your slip and say it once more.",) * 2,
        "hi": ("यह Astra ID हमारे रिकॉर्ड से मेल नहीं खाती। कृपया पर्ची देखकर एक बार फिर बताइए।", "Yeh Astra ID hamare record se mel nahin khaati. Kripya parchi dekhkar ek baar phir bataiye."),
        "kn": ("ಆ Astra ID ನಮ್ಮ ದಾಖಲೆಗೆ ಹೊಂದುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಚೀಟಿಯನ್ನು ನೋಡಿ ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.", "Aa Astra ID namma daakhalege honduttilla. Dayavittu cheetiyannu nodi innomme heli."),
        "ta": ("அந்த Astra ID எங்கள் பதிவுகளுடன் பொருந்தவில்லை. சீட்டைப் பார்த்து இன்னொரு முறை சொல்லுங்கள்.", "Andha Astra ID engal pathivugaludan porundhavillai. Seettai paarththu innoru murai sollungal."),
        "te": ("ఆ Astra ID మా రికార్డులతో సరిపోలలేదు. దయచేసి చీటీ చూసి మరోసారి చెప్పండి.", "Aa Astra ID maa recordulato saripolaledu. Dayachesi cheetee choosi marosaari cheppandi."),
    },
    "astra_id_ok": {
        "en": ("Thank you, your Astra ID matches.",) * 2,
        "hi": ("धन्यवाद, आपकी Astra ID सही है।", "Dhanyavaad, aapki Astra ID sahi hai."),
        "kn": ("ಧನ್ಯವಾದಗಳು, ನಿಮ್ಮ Astra ID ಹೊಂದುತ್ತದೆ.", "Dhanyavaadagalu, nimma Astra ID honduttade."),
        "ta": ("நன்றி, உங்கள் Astra ID பொருந்துகிறது.", "Nandri, ungal Astra ID porundhugirathu."),
        "te": ("ధన్యవాదాలు, మీ Astra ID సరిపోయింది.", "Dhanyavaadaalu, mee Astra ID saripoyindi."),
    },
    "astra_id_none": {
        "en": ("No problem.",) * 2,
        "hi": ("कोई बात नहीं।", "Koi baat nahin."),
        "kn": ("ಪರವಾಗಿಲ್ಲ.", "Paravaagilla."),
        "ta": ("பரவாயில்லை.", "Paravaayillai."),
        "te": ("పర్వాలేదు.", "Parvaaledu."),
    },
    "dob_ask": {
        "en": ("To confirm it is you, please tell me your date of birth. For example: 03 June 2000.",) * 2,
        "hi": ("पहचान के लिए कृपया अपनी जन्म तिथि बताइए। उदाहरण के लिए: 03 जून 2000।", "Pehchaan ke liye kripya apni janm tithi bataiye. Udaaharan ke liye: 03 June 2000."),
        "kn": ("ನಿಮ್ಮ ಗುರುತಿಗಾಗಿ, ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕ ಹೇಳಿ. ಉದಾಹರಣೆಗೆ: 03 ಜೂನ್ 2000.",
               "Nimma gurutigaagi, dayavittu nimma huttida dinaanka heli. Udaaharanege: 03 June 2000."),
        "ta": ("நீங்கள்தான் என்பதை உறுதிப்படுத்த, உங்கள் பிறந்த தேதியைச் சொல்லுங்கள். உதாரணமாக: 03 ஜூன் 2000.",
               "Neengal thaan enbathai urudhippaduththa, ungal pirandha thethiyai sollungal. Udhaaranamaaga: 03 June 2000."),
        "te": ("మీరేనని నిర్ధారించడానికి, దయచేసి మీ పుట్టిన తేదీ చెప్పండి. ఉదాహరణకు: 03 జూన్ 2000.",
               "Meerenani nirdhaarinchadaaniki, dayachesi mee puttina tedee cheppandi. Udaaharanaku: 03 June 2000."),
    },
    "dob_rephrase": {
        "en": ("Please say your date of birth like this: 03 June 2000.",) * 2,
        "hi": ("अपनी जन्म तिथि ऐसे बताइए: 03 जून 2000।", "Apni janm tithi aise bataiye: 03 June 2000."),
        "kn": ("ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕವನ್ನು ಹೀಗೆ ಹೇಳಿ: 03 ಜೂನ್ 2000.",
               "Nimma huttida dinaankavannu heege heli: 03 June 2000."),
        "ta": ("உங்கள் பிறந்த தேதியை இப்படிச் சொல்லுங்கள்: 03 ஜூன் 2000.",
               "Ungal pirandha thethiyai ippadi sollungal: 03 June 2000."),
        "te": ("మీ పుట్టిన తేదీని ఇలా చెప్పండి: 03 జూన్ 2000.", "Mee puttina tedeeni ilaa cheppandi: 03 June 2000."),
    },
    "dob_options": {
        "en": ("Please say only the numbers: day, then month, then year.",) * 2,
        "hi": ("कृपया सिर्फ़ अंक बोलिए: दिन, फिर महीना, फिर साल।", "Kripya sirf ank boliye: din, phir mahina, phir saal."),
        "kn": ("ದಯವಿಟ್ಟು ಸಂಖ್ಯೆಗಳನ್ನು ಮಾತ್ರ ಹೇಳಿ: ದಿನ, ತಿಂಗಳು, ನಂತರ ವರ್ಷ.",
               "Dayavittu sankhyegalannu maatra heli: dina, tingalu, nantara varsha."),
        "ta": ("எண்களை மட்டும் சொல்லுங்கள்: நாள், பிறகு மாதம், பிறகு வருடம்.",
               "Engalai mattum sollungal: naal, piragu maadham, piragu varudam."),
        "te": ("అంకెలు మాత్రమే చెప్పండి: రోజు, తర్వాత నెల, తర్వాత సంవత్సరం.",
               "Ankelu maatrame cheppandi: roju, tarvaata nela, tarvaata samvatsaram."),
    },
    "heard": {
        "en": ("I heard {value}.",) * 2,
        "hi": ("मैंने सुना {value}।", "Maine suna {value}."),
        "kn": ("ನಾನು ಕೇಳಿದ್ದು {value}.", "Naanu keliddu {value}."),
        "ta": ("நான் கேட்டது {value}.", "Naan kettadhu {value}."),
        "te": ("నేను విన్నది {value}.", "Nenu vinnadi {value}."),
    },
    "match": {
        "en": ("That matches our records.",) * 2,
        "hi": ("यह हमारे रिकॉर्ड से मेल खाता है।", "Yeh hamare record se mel khaata hai."),
        "kn": ("ಇದು ನಮ್ಮ ದಾಖಲೆಗೆ ಹೊಂದುತ್ತದೆ.", "Idu namma daakhalege honduttade."),
        "ta": ("இது எங்கள் பதிவுகளுடன் பொருந்துகிறது.", "Idhu engal pathivugaludan porundhugiradhu."),
        "te": ("ఇది మా రికార్డులతో సరిపోతుంది.", "Idi maa recordulato saripotundi."),
    },
    "no_match": {
        "en": ("That does not match our records.",) * 2,
        "hi": ("यह हमारे रिकॉर्ड से मेल नहीं खाता।", "Yeh hamare record se mel nahin khaata."),
        "kn": ("ಇದು ನಮ್ಮ ದಾಖಲೆಗೆ ಹೊಂದುತ್ತಿಲ್ಲ.", "Idu namma daakhalege honduttilla."),
        "ta": ("இது எங்கள் பதிவுகளுடன் பொருந்தவில்லை.", "Idhu engal pathivugaludan porundhavillai."),
        "te": ("ఇది మా రికార్డులతో సరిపోలడం లేదు.", "Idi maa recordulato saripoladam ledu."),
    },
    "pan_ask": {
        "en": ("Please tell me the last four digits of your PAN card.",) * 2,
        "hi": ("कृपया अपने PAN कार्ड के आख़िरी चार अंक बताइए।", "Kripya apne PAN card ke aakhri chaar ank bataiye."),
        "kn": ("ದಯವಿಟ್ಟು ನಿಮ್ಮ PAN ಕಾರ್ಡ್‌ನ ಕೊನೆಯ ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಹೇಳಿ.",
               "Dayavittu nimma PAN card na koneya naalku ankegalannu heli."),
        "ta": ("உங்கள் PAN கார்டின் கடைசி நான்கு இலக்கங்களைச் சொல்லுங்கள்.",
               "Ungal PAN cardin kadaisi naangu ilakkangalai sollungal."),
        "te": ("దయచేసి మీ PAN కార్డ్ చివరి నాలుగు అంకెలు చెప్పండి.", "Dayachesi mee PAN card chivari naalugu ankelu cheppandi."),
    },
    "pan_rephrase": {
        "en": ("Please say the four numbers of your PAN card, one by one.",) * 2,
        "hi": ("कृपया PAN कार्ड के चार अंक एक-एक करके बोलिए।", "Kripya PAN card ke chaar ank ek ek karke boliye."),
        "kn": ("ದಯವಿಟ್ಟು PAN ಕಾರ್ಡ್‌ನ ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಒಂದೊಂದಾಗಿ ಹೇಳಿ.",
               "Dayavittu PAN card na naalku ankegalannu ondondaagi heli."),
        "ta": ("PAN கார்டின் நான்கு இலக்கங்களை ஒவ்வொன்றாகச் சொல்லுங்கள்.",
               "PAN cardin naangu ilakkangalai ovvondraaga sollungal."),
        "te": ("PAN కార్డ్ నాలుగు అంకెలను ఒక్కొక్కటిగా చెప్పండి.", "PAN card naalugu ankelanu okkokkatigaa cheppandi."),
    },
    "pan_options": {
        "en": ("Say only four digits, for example: 1, 2, 3, 4.",) * 2,
        "hi": ("सिर्फ़ चार अंक बोलिए, जैसे: 1, 2, 3, 4।", "Sirf chaar ank boliye, jaise: 1, 2, 3, 4."),
        "kn": ("ನಾಲ್ಕು ಅಂಕೆಗಳನ್ನು ಮಾತ್ರ ಹೇಳಿ, ಉದಾಹರಣೆಗೆ: 1, 2, 3, 4.",
               "Naalku ankegalannu maatra heli, udaaharanege: 1, 2, 3, 4."),
        "ta": ("நான்கு இலக்கங்களை மட்டும் சொல்லுங்கள், உதாரணமாக: 1, 2, 3, 4.",
               "Naangu ilakkangalai mattum sollungal, udhaaranamaaga: 1, 2, 3, 4."),
        "te": ("నాలుగు అంకెలు మాత్రమే చెప్పండి, ఉదాహరణకు: 1, 2, 3, 4.",
               "Naalugu ankelu maatrame cheppandi, udaaharanaku: 1, 2, 3, 4."),
    },
    "otp_ask": {
        "en": ("I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. "
               "Please read the 4 digits to me.",) * 2,
        "hi": ("मैंने अभी आपके रजिस्टर्ड मोबाइल नंबर पर {business} का 4 अंकों का कॉल कोड SMS से भेजा है। कृपया वे 4 अंक मुझे पढ़कर सुनाइए।",
               "Maine abhi aapke registered mobile number par {business} ka 4 ankon ka call code SMS se bheja hai. Kripya ve 4 ank mujhe padhkar sunaiye."),
        "kn": ("ನಿಮ್ಮ ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಗೆ {business} ನಿಂದ 4 ಅಂಕೆಯ ಕರೆ ಕೋಡ್ ಅನ್ನು SMS ಮೂಲಕ ಈಗ ಕಳುಹಿಸಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಆ 4 ಅಂಕೆಗಳನ್ನು ಓದಿ ಹೇಳಿ.",
               "Nimma nondaayita mobile sankhyege {business} ninda 4 ankeya kare code annu SMS moolaka eega kaluhisiddene. Dayavittu aa 4 ankegalannu odi heli."),
        "ta": ("உங்கள் பதிவு செய்த மொபைல் எண்ணுக்கு {business} இலிருந்து 4 இலக்க அழைப்புக் குறியீட்டை SMS மூலம் இப்போது அனுப்பியுள்ளேன். அந்த 4 இலக்கங்களைப் படித்துச் சொல்லுங்கள்.",
               "Ungal pathivu seydha mobile ennukku {business} ilirundhu 4 ilakka azhaippu kuriyeettai SMS moolam ippodhu anuppiyullen. Andha 4 ilakkangalai padiththu sollungal."),
        "te": ("మీ నమోదు చేసిన మొబైల్ నంబర్‌కు {business} నుండి 4 అంకెల కాల్ కోడ్‌ను SMS ద్వారా ఇప్పుడే పంపాను. దయచేసి ఆ 4 అంకెలను చదివి చెప్పండి.",
               "Mee namodu chesina mobile number ku {business} nundi 4 ankela call code nu SMS dwaaraa ippude pampaanu. Dayachesi aa 4 ankelanu chadivi cheppandi."),
    },
    "otp_rephrase": {
        "en": ("Please open the SMS from {business} and read the 4 digits, one at a time.",) * 2,
        "hi": ("कृपया {business} का SMS खोलिए और 4 अंक एक-एक करके बोलिए।", "Kripya {business} ka SMS kholiye aur 4 ank ek ek karke boliye."),
        "kn": ("ದಯವಿಟ್ಟು {business} ನ SMS ತೆರೆದು 4 ಅಂಕೆಗಳನ್ನು ಒಂದೊಂದಾಗಿ ಹೇಳಿ.", "Dayavittu {business} na SMS teredu 4 ankegalannu ondondaagi heli."),
        "ta": ("{business} இன் SMS ஐத் திறந்து 4 இலக்கங்களை ஒவ்வொன்றாகச் சொல்லுங்கள்.",
               "{business} in SMS ai thirandhu 4 ilakkangalai ovvondraaga sollungal."),
        "te": ("దయచేసి {business} SMS తెరిచి 4 అంకెలను ఒక్కొక్కటిగా చెప్పండి.", "Dayachesi {business} SMS terichi 4 ankelanu okkokkatigaa cheppandi."),
    },
    "otp_ok": {
        "en": ("Thank you, the code matches.",) * 2,
        "hi": ("धन्यवाद, कोड सही है।", "Dhanyavaad, code sahi hai."),
        "kn": ("ಧನ್ಯವಾದಗಳು, ಕೋಡ್ ಹೊಂದುತ್ತದೆ.", "Dhanyavaadagalu, code honduttade."),
        "ta": ("நன்றி, குறியீடு பொருந்துகிறது.", "Nandri, kuriyeedu porundhugiradhu."),
        "te": ("ధన్యవాదాలు, కోడ్ సరిపోయింది.", "Dhanyavaadaalu, code saripoyindi."),
    },
    "otp_wrong": {
        "en": ("That code does not match.",) * 2,
        "hi": ("यह कोड मेल नहीं खाता।", "Yeh code mel nahin khaata."),
        "kn": ("ಆ ಕೋಡ್ ಹೊಂದುತ್ತಿಲ್ಲ.", "Aa code honduttilla."),
        "ta": ("அந்தக் குறியீடு பொருந்தவில்லை.", "Andha kuriyeedu porundhavillai."),
        "te": ("ఆ కోడ్ సరిపోలేదు.", "Aa code saripoledu."),
    },
    "otp_unavailable": {
        "en": ("We could not send the SMS code right now, so a staff member will double-check this call.",) * 2,
        "hi": ("हम अभी SMS कोड नहीं भेज पाए, इसलिए एक कर्मचारी इस कॉल की दोबारा जाँच करेंगे।",
               "Hum abhi SMS code nahin bhej paaye, isliye ek karmachaari is call ki dobara jaanch karenge."),
        "kn": ("ಈಗ SMS ಕೋಡ್ ಕಳುಹಿಸಲು ಆಗಲಿಲ್ಲ, ಆದ್ದರಿಂದ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ಈ ಕರೆಯನ್ನು ಮತ್ತೊಮ್ಮೆ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
               "Eega SMS code kaluhisalu aagalilla, aaddarinda sibbandiyobbaru ee kareyannu mattomme parisheelisuttaare."),
        "ta": ("இப்போது SMS குறியீட்டை அனுப்ப முடியவில்லை, எனவே ஊழியர் ஒருவர் இந்த அழைப்பை மீண்டும் சரிபார்ப்பார்.",
               "Ippodhu SMS kuriyeettai anuppa mudiyavillai, enave oozhiyar oruvar indha azhaippai meendum saripaarppaar."),
        "te": ("ఇప్పుడు SMS కోడ్ పంపలేకపోయాము, కాబట్టి సిబ్బంది ఒకరు ఈ కాల్‌ను మళ్ళీ పరిశీలిస్తారు.",
               "Ippudu SMS code pampalekapoyaamu, kaabatti sibbandi okaru ee call nu malli pariseelistaaru."),
    },
    "verify_failed": {
        "en": ("Sorry, I could not verify your identity. A staff member from {business} will call you back. Goodbye.",) * 2,
        "hi": ("माफ़ कीजिए, हम आपकी पहचान की पुष्टि नहीं कर पाए। {business} से एक कर्मचारी आपको वापस कॉल करेंगे। नमस्ते।",
               "Maaf kijiye, hum aapki pehchaan ki pushti nahin kar paaye. {business} se ek karmachaari aapko wapas call karenge. Namaste."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನಿಮ್ಮ ಗುರುತನ್ನು ದೃಢೀಕರಿಸಲು ಆಗಲಿಲ್ಲ. {business} ನಿಂದ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
               "Kshamisi, nimma gurutannu dhrudheekarisalu aagalilla. {business} ninda sibbandiyobbaru nimage matte kare maaduttaare."),
        "ta": ("மன்னிக்கவும், உங்கள் அடையாளத்தை உறுதிப்படுத்த முடியவில்லை. {business} ஊழியர் ஒருவர் உங்களை மீண்டும் அழைப்பார். வணக்கம்.",
               "Mannikkavum, ungal adaiyaalaththai urudhippaduththa mudiyavillai. {business} oozhiyar oruvar ungalai meendum azhaippaar. Vanakkam."),
        "te": ("క్షమించండి, మీ గుర్తింపును నిర్ధారించలేకపోయాము. {business} నుండి సిబ్బంది ఒకరు మీకు మళ్ళీ కాల్ చేస్తారు. నమస్కారం.",
               "Kshaminchandi, mee gurtimpunu nirdhaarinchalekapoyaamu. {business} nundi sibbandi okaru meeku malli call chestaaru. Namaskaaram."),
    },
    "confirm_name": {
        "en": ("Your name in our records is {value}. Is this correct?",) * 2,
        "hi": ("हमारे रिकॉर्ड में आपका नाम {value} है। क्या यह सही है?", "Hamare record mein aapka naam {value} hai. Kya yeh sahi hai?"),
        "kn": ("ನಮ್ಮ ದಾಖಲೆಯಲ್ಲಿ ನಿಮ್ಮ ಹೆಸರು {value}. ಇದು ಸರಿಯೇ?", "Namma daakhaleyalli nimma hesaru {value}. Idu sariye?"),
        "ta": ("எங்கள் பதிவில் உங்கள் பெயர் {value}. இது சரியா?", "Engal pathivil ungal peyar {value}. Idhu sariyaa?"),
        "te": ("మా రికార్డులో మీ పేరు {value}. ఇది సరైనదేనా?", "Maa recordulo mee peru {value}. Idi sarainadenaa?"),
    },
    "confirm_address": {
        "en": ("Your address in our records is {value}. Is this correct?",) * 2,
        "hi": ("हमारे रिकॉर्ड में आपका पता {value} है। क्या यह सही है?", "Hamare record mein aapka pata {value} hai. Kya yeh sahi hai?"),
        "kn": ("ನಮ್ಮ ದಾಖಲೆಯಲ್ಲಿ ನಿಮ್ಮ ವಿಳಾಸ {value}. ಇದು ಸರಿಯೇ?", "Namma daakhaleyalli nimma vilaasa {value}. Idu sariye?"),
        "ta": ("எங்கள் பதிவில் உங்கள் முகவரி {value}. இது சரியா?", "Engal pathivil ungal mugavari {value}. Idhu sariyaa?"),
        "te": ("మా రికార్డులో మీ చిరునామా {value}. ఇది సరైనదేనా?", "Maa recordulo mee chirunaamaa {value}. Idi sarainadenaa?"),
    },
    "ask_correct_name": {
        "en": ("Okay. Please tell me your correct name.",) * 2,
        "hi": ("ठीक है। कृपया अपना सही नाम बताइए।", "Theek hai. Kripya apna sahi naam bataiye."),
        "kn": ("ಸರಿ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸರಿಯಾದ ಹೆಸರು ಹೇಳಿ.", "Sari. Dayavittu nimma sariyaada hesaru heli."),
        "ta": ("சரி. உங்கள் சரியான பெயரைச் சொல்லுங்கள்.", "Sari. Ungal sariyaana peyarai sollungal."),
        "te": ("సరే. దయచేసి మీ సరైన పేరు చెప్పండి.", "Sare. Dayachesi mee saraina peru cheppandi."),
    },
    "ask_correct_address": {
        "en": ("Okay. Please tell me your correct address.",) * 2,
        "hi": ("ठीक है। कृपया अपना सही पता बताइए।", "Theek hai. Kripya apna sahi pata bataiye."),
        "kn": ("ಸರಿ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸರಿಯಾದ ವಿಳಾಸ ಹೇಳಿ.", "Sari. Dayavittu nimma sariyaada vilaasa heli."),
        "ta": ("சரி. உங்கள் சரியான முகவரியைச் சொல்லுங்கள்.", "Sari. Ungal sariyaana mugavariyai sollungal."),
        "te": ("సరే. దయచేసి మీ సరైన చిరునామా చెప్పండి.", "Sare. Dayachesi mee saraina chirunaamaa cheppandi."),
    },
    "correction_repeat": {
        "en": ("I heard: {value}. Is that correct?",) * 2,
        "hi": ("मैंने सुना: {value}। क्या यह सही है?", "Maine suna: {value}. Kya yeh sahi hai?"),
        "kn": ("ನಾನು ಕೇಳಿದ್ದು: {value}. ಇದು ಸರಿಯೇ?", "Naanu keliddu: {value}. Idu sariye?"),
        "ta": ("நான் கேட்டது: {value}. இது சரியா?", "Naan kettadhu: {value}. Idhu sariyaa?"),
        "te": ("నేను విన్నది: {value}. ఇది సరైనదేనా?", "Nenu vinnadi: {value}. Idi sarainadenaa?"),
    },
    "correction_saved": {
        "en": ("Thank you, I have noted this for our staff to update.",) * 2,
        "hi": ("धन्यवाद, मैंने यह बदलाव हमारे स्टाफ़ के लिए नोट कर लिया है।",
               "Dhanyavaad, maine yeh badlaav hamare staff ke liye note kar liya hai."),
        "kn": ("ಧನ್ಯವಾದಗಳು, ಈ ಬದಲಾವಣೆಯನ್ನು ನಮ್ಮ ಸಿಬ್ಬಂದಿಗಾಗಿ ಗುರುತು ಮಾಡಿಕೊಂಡಿದ್ದೇನೆ.",
               "Dhanyavaadagalu, ee badalaavaneyannu namma sibbandigaagi gurutu maadikondiddene."),
        "ta": ("நன்றி, இந்த மாற்றத்தை எங்கள் ஊழியர்கள் புதுப்பிக்கக் குறித்துக்கொண்டேன்.",
               "Nandri, indha maatraththai engal oozhiyargal pudhuppikka kuriththukkonden."),
        "te": ("ధన్యవాదాలు, ఈ మార్పును మా సిబ్బంది నవీకరించడానికి నమోదు చేసుకున్నాను.",
               "Dhanyavaadaalu, ee maarpunu maa sibbandi naveekarinchadaaniki namodu chesukunnaanu."),
    },
    "closing_ok": {
        "en": ("All your details are confirmed. Thank you, {name}. Have a good day. Goodbye.",) * 2,
        "hi": ("आपकी सारी जानकारी की पुष्टि हो गई है। धन्यवाद {name} जी, आपका दिन शुभ हो। नमस्ते।",
               "Aapki saari jaankari ki pushti ho gayi hai. Dhanyavaad {name} ji, aapka din shubh ho. Namaste."),
        "kn": ("ನಿಮ್ಮ ಎಲ್ಲಾ ವಿವರಗಳು ದೃಢೀಕರಿಸಲ್ಪಟ್ಟಿವೆ. ಧನ್ಯವಾದಗಳು {name} ಅವರೇ. ಶುಭ ದಿನ.",
               "Nimma ella vivaragalu dhrudheekarisalpattive. Dhanyavaadagalu {name} avare. Shubha dina."),
        "ta": ("உங்கள் விவரங்கள் அனைத்தும் உறுதிப்படுத்தப்பட்டன. நன்றி {name} அவர்களே. நல்ல நாளாக அமையட்டும். வணக்கம்.",
               "Ungal vivarangal anaiththum urudhippaduththappattana. Nandri {name} avargale. Nalla naalaaga amaiyattum. Vanakkam."),
        "te": ("మీ వివరాలన్నీ నిర్ధారించబడ్డాయి. ధన్యవాదాలు {name} గారు. శుభదినం. నమస్కారం.",
               "Mee vivaraalannee nirdhaarinchabaddaayi. Dhanyavaadaalu {name} gaaru. Shubhadinam. Namaskaaram."),
    },
    "closing_corrections": {
        "en": ("Thank you, {name}. Your details are confirmed, and our staff will check your correction. Goodbye.",) * 2,
        "hi": ("धन्यवाद {name} जी। आपकी जानकारी की पुष्टि हो गई है और आपका बदलाव हमारा स्टाफ़ जाँचेगा। नमस्ते।",
               "Dhanyavaad {name} ji. Aapki jaankari ki pushti ho gayi hai aur aapka badlaav hamara staff jaanchega. Namaste."),
        "kn": ("ಧನ್ಯವಾದಗಳು {name} ಅವರೇ. ನಿಮ್ಮ ವಿವರಗಳು ದೃಢೀಕರಿಸಲ್ಪಟ್ಟಿವೆ, ನಿಮ್ಮ ಬದಲಾವಣೆಯನ್ನು ನಮ್ಮ ಸಿಬ್ಬಂದಿ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
               "Dhanyavaadagalu {name} avare. Nimma vivaragalu dhrudheekarisalpattive, nimma badalaavaneyannu namma sibbandi parisheelisuttaare."),
        "ta": ("நன்றி {name} அவர்களே. உங்கள் விவரங்கள் உறுதிப்படுத்தப்பட்டன, உங்கள் திருத்தத்தை எங்கள் ஊழியர்கள் சரிபார்ப்பார்கள். வணக்கம்.",
               "Nandri {name} avargale. Ungal vivarangal urudhippaduththappattana, ungal thiruththaththai engal oozhiyargal saripaarppaargal. Vanakkam."),
        "te": ("ధన్యవాదాలు {name} గారు. మీ వివరాలు నిర్ధారించబడ్డాయి, మీ సవరణను మా సిబ్బంది పరిశీలిస్తారు. నమస్కారం.",
               "Dhanyavaadaalu {name} gaaru. Mee vivaraalu nirdhaarinchabaddaayi, mee savarananu maa sibbandi pariseelistaaru. Namaskaaram."),
    },
    "handoff": {
        "en": ("Sure. I will ask a staff member from {business} to call you. Thank you. Goodbye.",) * 2,
        "hi": ("ज़रूर। मैं {business} के एक कर्मचारी को आपको कॉल करने के लिए कहूँगी। धन्यवाद, नमस्ते।",
               "Zaroor. Main {business} ke ek karmachaari ko aapko call karne ke liye kahungi. Dhanyavaad, namaste."),
        "kn": ("ಖಂಡಿತ. {business} ನ ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ. ಧನ್ಯವಾದಗಳು.",
               "Khanditha. {business} na sibbandiyobbaru nimage kare maaduttaare. Dhanyavaadagalu."),
        "ta": ("நிச்சயமாக. {business} ஊழியர் ஒருவர் உங்களை அழைப்பார். நன்றி. வணக்கம்.",
               "Nichchayamaaga. {business} oozhiyar oruvar ungalai azhaippaar. Nandri. Vanakkam."),
        "te": ("తప్పకుండా. {business} సిబ్బంది ఒకరు మీకు కాల్ చేస్తారు. ధన్యవాదాలు. నమస్కారం.",
               "Tappakundaa. {business} sibbandi okaru meeku call chestaaru. Dhanyavaadaalu. Namaskaaram."),
    },
    "too_many": {
        "en": ("Sorry, I am having trouble understanding. A staff member will call you back. Goodbye.",) * 2,
        "hi": ("माफ़ कीजिए, मुझे समझने में दिक्कत हो रही है। एक कर्मचारी आपको वापस कॉल करेंगे। नमस्ते।",
               "Maaf kijiye, mujhe samajhne mein dikkat ho rahi hai. Ek karmachaari aapko wapas call karenge. Namaste."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ಕಷ್ಟವಾಗುತ್ತಿದೆ. ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
               "Kshamisi, nanage arthamaadikollalu kashtavaaguttide. Sibbandiyobbaru nimage matte kare maaduttaare."),
        "ta": ("மன்னிக்கவும், எனக்குப் புரிந்துகொள்வதில் சிரமம் உள்ளது. ஊழியர் ஒருவர் உங்களை மீண்டும் அழைப்பார். வணக்கம்.",
               "Mannikkavum, enakku purindhukolvadhil siramam ulladhu. Oozhiyar oruvar ungalai meendum azhaippaar. Vanakkam."),
        "te": ("క్షమించండి, నాకు అర్థం చేసుకోవడంలో ఇబ్బందిగా ఉంది. సిబ్బంది ఒకరు మీకు మళ్ళీ కాల్ చేస్తారు. నమస్కారం.",
               "Kshaminchandi, naaku artham chesukovadamlo ibbandigaa undi. Sibbandi okaru meeku malli call chestaaru. Namaskaaram."),
    },
    "sorry_hear": {
        "en": ("Sorry, I couldn't hear you. Could you say that again?",) * 2,
        "hi": ("माफ़ कीजिए, आपकी आवाज़ नहीं आई। क्या आप फिर से बोल सकते हैं?",
               "Maaf kijiye, aapki awaaz nahin aayi. Kya aap phir se bol sakte hain?"),
        "kn": ("ಕ್ಷಮಿಸಿ, ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?",
               "Kshamisi, nimma dhwani kelisalilla. Dayavittu mattomme helutteera?"),
        "ta": ("மன்னிக்கவும், உங்கள் குரல் கேட்கவில்லை. மீண்டும் சொல்ல முடியுமா?",
               "Mannikkavum, ungal kural ketkavillai. Meendum solla mudiyumaa?"),
        "te": ("క్షమించండి, మీ గొంతు వినిపించలేదు. మళ్ళీ చెప్పగలరా?", "Kshaminchandi, mee gontu vinipinchaledu. Malli cheppagalaraa?"),
    },
    "no_answer_end": {
        "en": ("I still can't hear you. We will call you again later. Goodbye.",) * 2,
        "hi": ("अभी भी आवाज़ नहीं आ रही। हम आपको बाद में फिर कॉल करेंगे। नमस्ते।",
               "Abhi bhi awaaz nahin aa rahi. Hum aapko baad mein phir call karenge. Namaste."),
        "kn": ("ಇನ್ನೂ ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಿಸುತ್ತಿಲ್ಲ. ನಾವು ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇವೆ.",
               "Innoo nimma dhwani kelisuttilla. Naavu nantara matte kare maadutteve."),
        "ta": ("இன்னும் உங்கள் குரல் கேட்கவில்லை. பிறகு மீண்டும் அழைக்கிறோம். வணக்கம்.",
               "Innum ungal kural ketkavillai. Piragu meendum azhaikkirom. Vanakkam."),
        "te": ("ఇంకా మీ గొంతు వినిపించడం లేదు. తర్వాత మళ్ళీ కాల్ చేస్తాము. నమస్కారం.",
               "Inkaa mee gontu vinipinchadam ledu. Tarvaata malli call chestaamu. Namaskaaram."),
    },
    "unclear": {
        "en": ("Sorry, I didn't understand.",) * 2,
        "hi": ("माफ़ कीजिए, मैं समझ नहीं पाई।", "Maaf kijiye, main samajh nahin paayi."),
        "kn": ("ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ.", "Kshamisi, nanage arthavaagalilla."),
        "ta": ("மன்னிக்கவும், எனக்குப் புரியவில்லை.", "Mannikkavum, enakku puriyavillai."),
        "te": ("క్షమించండి, నాకు అర్థం కాలేదు.", "Kshaminchandi, naaku artham kaaledu."),
    },
    "lang_offer": {
        "en": ("If you'd prefer another language, just say its name.",) * 2,
        "hi": ("अगर आप किसी और भाषा में बात करना चाहें, तो बस उस भाषा का नाम बोलिए।",
               "Agar aap kisi aur bhasha mein baat karna chahein, to bas us bhasha ka naam boliye."),
        "kn": ("ಬೇರೆ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಬೇಕಾದರೆ, ಆ ಭಾಷೆಯ ಹೆಸರು ಹೇಳಿ.", "Bere bhaasheyalli maatanaadabekaadare, aa bhaasheya hesaru heli."),
        "ta": ("வேறு மொழியில் பேச விரும்பினால், அந்த மொழியின் பெயரைச் சொல்லுங்கள்.",
               "Veru mozhiyil pesa virumbinaal, andha mozhiyin peyarai sollungal."),
        "te": ("వేరే భాషలో మాట్లాడాలనుకుంటే, ఆ భాష పేరు చెప్పండి.", "Vere bhaashalo maatlaadaalanukunte, aa bhaasha peru cheppandi."),
    },
    "lang_switched": {
        "en": ("Sure, let's continue in English.",) * 2,
        "hi": ("ठीक है, हिंदी में बात करते हैं।", "Theek hai, Hindi mein baat karte hain."),
        "kn": ("ಸರಿ, ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡೋಣ.", "Sari, Kannadadalli maatanaadona."),
        "ta": ("சரி, தமிழில் பேசலாம்.", "Sari, Thamizhil pesalaam."),
        "te": ("సరే, తెలుగులో మాట్లాడదాం.", "Sare, Telugulo maatlaadadaam."),
    },
    # ---- turn-taking: barge-in, side conversations ("digressions") and resume
    "resume_bridge": {
        "en": ("To pick up where I left off:",) * 2,
        "hi": ("जहाँ हम रुके थे, वहीं से आगे बढ़ते हैं:", "Jahaan hum ruke the, wahin se aage badhte hain:"),
        "kn": ("ನಾವು ನಿಲ್ಲಿಸಿದ್ದಲ್ಲಿಂದ ಮುಂದುವರಿಸುತ್ತೇನೆ:", "Naavu nillisiddallinda munduvarisuttene:"),
        "ta": ("நிறுத்திய இடத்திலிருந்து தொடர்கிறேன்:", "Niruththiya idaththilirundhu thodargiren:"),
        "te": ("ఆపిన చోటు నుండి కొనసాగిస్తాను:", "Aapina chotu nundi konasaagistaanu:"),
    },
    "continue_check": {
        "en": ("Shall we continue?",) * 2,
        "hi": ("क्या हम आगे बढ़ें?", "Kya hum aage badhein?"),
        "kn": ("ನಾವು ಮುಂದುವರಿಸೋಣವೇ?", "Naavu munduvarisonave?"),
        "ta": ("நாம் தொடரலாமா?", "Naam thodaralaamaa?"),
        "te": ("మనం కొనసాగిద్దామా?", "Manam konasaagiddaamaa?"),
    },
    "finish_notice_first": {
        "en": ("One moment, please let me finish the notice first.",) * 2,
        "hi": ("एक पल, कृपया पहले मुझे सूचना पूरी करने दीजिए।", "Ek pal, kripya pehle mujhe soochna poori karne dijiye."),
        "kn": ("ಒಂದು ಕ್ಷಣ, ದಯವಿಟ್ಟು ಮೊದಲು ಸೂಚನೆಯನ್ನು ಪೂರ್ಣಗೊಳಿಸಲು ಬಿಡಿ.", "Ondu kshana, dayavittu modalu soochaneyannu poornagolisalu bidi."),
        "ta": ("ஒரு நிமிடம், முதலில் அறிவிப்பை முடிக்க விடுங்கள்.", "Oru nimidam, mudhalil arivippai mudikka vidungal."),
        "te": ("ఒక్క క్షణం, ముందుగా సూచనను పూర్తి చేయనివ్వండి.", "Okka kshanam, mundugaa soochananu poorti cheyanivvandi."),
    },
    "side_future_call": {
        "en": ("Yes, we can call you again if you would like. You can say call me later at any time.",) * 2,
        "hi": ("जी हाँ, आप चाहें तो हम आपको फिर कॉल कर सकते हैं। आप कभी भी 'बाद में कॉल करो' कह सकते हैं।",
               "Ji haan, aap chahein to hum aapko phir call kar sakte hain. Aap kabhi bhi 'baad mein call karo' keh sakte hain."),
        "kn": ("ಹೌದು, ನೀವು ಬಯಸಿದರೆ ನಾವು ಮತ್ತೆ ಕರೆ ಮಾಡಬಹುದು. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ 'ಆಮೇಲೆ ಕರೆ ಮಾಡಿ' ಎಂದು ಹೇಳಬಹುದು.",
               "Houdu, neevu bayasidare naavu matte kare maadabahudu. Neevu yaavaaga bekaadaru 'aamele kare maadi' endu helabahudu."),
        "ta": ("ஆமாம், நீங்கள் விரும்பினால் மீண்டும் அழைக்கலாம். எப்போது வேண்டுமானாலும் 'பிறகு அழையுங்கள்' என்று சொல்லலாம்.",
               "Aamaam, neengal virumbinaal meendum azhaikkalaam. Eppothu vendumaanaalum 'piragu azhaiyungal' endru sollalaam."),
        "te": ("అవును, మీరు కోరుకుంటే మళ్ళీ కాల్ చేయగలము. మీరు ఎప్పుడైనా 'తర్వాత కాల్ చేయండి' అని చెప్పవచ్చు.",
               "Avunu, meeru korukunte malli call cheyagalamu. Meeru eppudainaa 'tarvaata call cheyandi' ani cheppavachchu."),
    },
    "side_purpose": {
        "en": ("This call is only to confirm your KYC details for {business}. "
               "We will never ask for your bank OTP, PIN or password.",) * 2,
        "hi": ("यह कॉल सिर्फ़ {business} के लिए आपकी KYC जानकारी की पुष्टि के लिए है। हम कभी भी आपका बैंक OTP, PIN या पासवर्ड नहीं माँगेंगे।",
               "Yeh call sirf {business} ke liye aapki KYC jaankari ki pushti ke liye hai. Hum kabhi bhi aapka bank OTP, PIN ya password nahin maangenge."),
        "kn": ("ಈ ಕರೆ {business} ಗಾಗಿ ನಿಮ್ಮ KYC ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸಲು ಮಾತ್ರ. ನಾವು ನಿಮ್ಮ ಬ್ಯಾಂಕ್ OTP, PIN ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಅನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ.",
               "Ee kare {business} gaagi nimma KYC vivaragalannu dhrudheekarisalu maatra. Naavu nimma bank OTP, PIN athava password annu endigu keluvudilla."),
        "ta": ("இந்த அழைப்பு {business} க்காக உங்கள் KYC விவரங்களை உறுதிப்படுத்த மட்டுமே. உங்கள் வங்கி OTP, PIN அல்லது கடவுச்சொல்லை நாங்கள் ஒருபோதும் கேட்க மாட்டோம்.",
               "Indha azhaippu {business} kkaaga ungal KYC vivarangalai urudhippaduththa mattume. Ungal vangi OTP, PIN allathu kadavuchollai naangal orupothum ketka maattom."),
        "te": ("ఈ కాల్ {business} కోసం మీ KYC వివరాలను నిర్ధారించడానికి మాత్రమే. మేము మీ బ్యాంక్ OTP, PIN లేదా పాస్‌వర్డ్ ఎప్పుడూ అడగము.",
               "Ee call {business} kosam mee KYC vivaraalanu nirdhaarinchadaaniki maatrame. Memu mee bank OTP, PIN leda password eppudoo adagamu."),
    },
    "side_identity": {
        "en": ("I am Astra, an automated voice assistant from {business}. You can ask for a person at any time.",) * 2,
        "hi": ("मैं Astra हूँ, {business} की स्वचालित वॉइस असिस्टेंट। आप कभी भी किसी इंसान से बात करने को कह सकते हैं।",
               "Main Astra hoon, {business} ki swachalit voice assistant. Aap kabhi bhi kisi insaan se baat karne ko keh sakte hain."),
        "kn": ("ನಾನು Astra, {business} ನ ಸ್ವಯಂಚಾಲಿತ ಧ್ವನಿ ಸಹಾಯಕಿ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ವ್ಯಕ್ತಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಕೇಳಬಹುದು.",
               "Naanu Astra, {business} na swayamchaalita dhwani sahaayaki. Neevu yaavaaga bekaadaru vyaktiyondige maatanaadalu kelabahudu."),
        "ta": ("நான் Astra, {business} இன் தானியங்கி குரல் உதவியாளர். எப்போது வேண்டுமானாலும் ஒரு நபரிடம் பேசக் கேட்கலாம்.",
               "Naan Astra, {business} in thaaniyangi kural udhaviyaalar. Eppothu vendumaanaalum oru nabaridam pesa ketkalaam."),
        "te": ("నేను Astra, {business} యొక్క ఆటోమేటెడ్ వాయిస్ అసిస్టెంట్. మీరు ఎప్పుడైనా ఒక వ్యక్తితో మాట్లాడాలని అడగవచ్చు.",
               "Nenu Astra, {business} yokka automated voice assistant. Meeru eppudainaa oka vyaktito maatlaadaalani adagavachchu."),
    },
    "side_how_long": {
        "en": ("It takes about two minutes.",) * 2,
        "hi": ("इसमें लगभग दो मिनट लगते हैं।", "Ismein lagbhag do minute lagte hain."),
        "kn": ("ಇದಕ್ಕೆ ಸುಮಾರು ಎರಡು ನಿಮಿಷ ಬೇಕಾಗುತ್ತದೆ.", "Idakke sumaaru eradu nimisha bekaaguttade."),
        "ta": ("இதற்கு சுமார் இரண்டு நிமிடங்கள் ஆகும்.", "Idharku sumaar irandu nimidangal aagum."),
        "te": ("దీనికి సుమారు రెండు నిమిషాలు పడుతుంది.", "Deeniki sumaaru rendu nimishaalu padutundi."),
    },
    "side_wait": {
        "en": ("Sure, take your time. Say continue when you are ready.",) * 2,
        "hi": ("ज़रूर, आराम से। तैयार हों तो 'आगे बढ़िए' कहिए।", "Zaroor, aaraam se. Taiyaar hon to 'aage badhiye' kahiye."),
        "kn": ("ಖಂಡಿತ, ಆರಾಮವಾಗಿ. ಸಿದ್ಧರಾದಾಗ 'ಮುಂದುವರಿಸಿ' ಎಂದು ಹೇಳಿ.", "Khanditha, aaraamavaagi. Siddharaadaaga 'munduvarisi' endu heli."),
        "ta": ("நிச்சயமாக, நிதானமாக. தயாரானதும் 'தொடருங்கள்' என்று சொல்லுங்கள்.", "Nichchayamaaga, nidhaanamaaga. Thayaaraanadhum 'thodarungal' endru sollungal."),
        "te": ("తప్పకుండా, తీరికగా. సిద్ధమైనప్పుడు 'కొనసాగించండి' అని చెప్పండి.", "Tappakundaa, teerikagaa. Siddhamainappudu 'konasaaginchandi' ani cheppandi."),
    },
    "side_other": {
        "en": ("On this call I can only help with confirming your KYC details. For anything else, you can ask for a person.",) * 2,
        "hi": ("इस कॉल पर मैं सिर्फ़ आपकी KYC जानकारी की पुष्टि में मदद कर सकती हूँ। बाकी किसी बात के लिए आप किसी इंसान से बात करने को कह सकते हैं।",
               "Is call par main sirf aapki KYC jaankari ki pushti mein madad kar sakti hoon. Baaki kisi baat ke liye aap kisi insaan se baat karne ko keh sakte hain."),
        "kn": ("ಈ ಕರೆಯಲ್ಲಿ ನಾನು ನಿಮ್ಮ KYC ವಿವರಗಳ ದೃಢೀಕರಣಕ್ಕೆ ಮಾತ್ರ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ಬೇರೆ ವಿಷಯಕ್ಕಾಗಿ ವ್ಯಕ್ತಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಕೇಳಬಹುದು.",
               "Ee kareyalli naanu nimma KYC vivaragala dhrudheekaranakke maatra sahaaya maadaballe. Bere vishayakkaagi vyaktiyondige maatanaadalu kelabahudu."),
        "ta": ("இந்த அழைப்பில் உங்கள் KYC விவரங்களை உறுதிப்படுத்த மட்டுமே என்னால் உதவ முடியும். வேறு எதற்கும் ஒரு நபரிடம் பேசக் கேட்கலாம்.",
               "Indha azhaippil ungal KYC vivarangalai urudhippaduththa mattume ennaal udhava mudiyum. Veru edharkum oru nabaridam pesa ketkalaam."),
        "te": ("ఈ కాల్‌లో మీ KYC వివరాలను నిర్ధారించడంలో మాత్రమే నేను సహాయం చేయగలను. వేరే విషయానికి ఒక వ్యక్తితో మాట్లాడాలని అడగవచ్చు.",
               "Ee call lo mee KYC vivaraalanu nirdhaarinchadamlo maatrame nenu sahaayam cheyagalanu. Vere vishayaaniki oka vyaktito maatlaadaalani adagavachchu."),
    },
    "resume_declined": {
        "en": ("No problem. Would you like us to call you back later instead?",) * 2,
        "hi": ("कोई बात नहीं। क्या हम आपको बाद में कॉल करें?", "Koi baat nahin. Kya hum aapko baad mein call karein?"),
        "kn": ("ಪರವಾಗಿಲ್ಲ. ನಾವು ನಿಮಗೆ ಆಮೇಲೆ ಕರೆ ಮಾಡಬೇಕೆ?", "Paravaagilla. Naavu nimage aamele kare maadabeke?"),
        "ta": ("பரவாயில்லை. பிறகு உங்களை அழைக்கட்டுமா?", "Paravaayillai. Piragu ungalai azhaikkattumaa?"),
        "te": ("పర్వాలేదు. తర్వాత మీకు కాల్ చేయమంటారా?", "Parvaaledu. Tarvaata meeku call cheyamantaaraa?"),
    },
    # ---- talking like a person: empathy, choices, varied check-ins, everyday knowledge
    "emp_angry": {
        "en": ("I'm really sorry for the trouble. I'll keep this quick.",) * 2,
        "hi": ("परेशानी के लिए सच में माफ़ी चाहती हूँ। मैं जल्दी ख़त्म करूँगी।", "Pareshani ke liye sach mein maafi chahti hoon. Main jaldi khatam karungi."),
        "kn": ("ತೊಂದರೆಗಾಗಿ ನಿಜವಾಗಿಯೂ ಕ್ಷಮಿಸಿ. ನಾನು ಬೇಗ ಮುಗಿಸುತ್ತೇನೆ.", "Tondaregaagi nijavaagiyoo kshamisi. Naanu bega mugisuttene."),
        "ta": ("சிரமத்துக்கு உண்மையிலேயே மன்னிக்கவும். நான் சீக்கிரம் முடிக்கிறேன்.", "Siramaththukku unmaiyileye mannikkavum. Naan seekkiram mudikkiren."),
        "te": ("ఇబ్బందికి నిజంగా క్షమించండి. నేను త్వరగా ముగిస్తాను.", "Ibbandiki nijamgaa kshaminchandi. Nenu twaragaa mugistaanu."),
    },
    "emp_worried": {
        "en": ("I completely understand. It is good to be careful on calls like this.",) * 2,
        "hi": ("मैं पूरी तरह समझती हूँ। ऐसी कॉल पर सावधान रहना अच्छी बात है।", "Main poori tarah samajhti hoon. Aisi call par saavdhaan rehna achhi baat hai."),
        "kn": ("ನನಗೆ ಸಂಪೂರ್ಣ ಅರ್ಥವಾಗುತ್ತದೆ. ಇಂತಹ ಕರೆಗಳಲ್ಲಿ ಎಚ್ಚರವಾಗಿರುವುದು ಒಳ್ಳೆಯದು.", "Nanage sampoorna arthavaaguttade. Intaha karegalalli echcharavaagiruvudu olleyadu."),
        "ta": ("எனக்கு முழுமையாகப் புரிகிறது. இப்படிப்பட்ட அழைப்புகளில் கவனமாக இருப்பது நல்லது.", "Enakku muzhumaiyaaga purigiradhu. Ippadippatta azhaippugalil kavanamaaga iruppadhu nalladhu."),
        "te": ("నాకు పూర్తిగా అర్థమైంది. ఇలాంటి కాల్స్‌లో జాగ్రత్తగా ఉండటం మంచిదే.", "Naaku poortigaa arthamaindi. Ilaanti calls lo jaagrattagaa undatam manchide."),
    },
    "emp_confused": {
        "en": ("No problem, let me put it more simply.",) * 2,
        "hi": ("कोई बात नहीं, मैं आसान तरीके से बताती हूँ।", "Koi baat nahin, main aasaan tareeke se batati hoon."),
        "kn": ("ಪರವಾಗಿಲ್ಲ, ನಾನು ಸುಲಭವಾಗಿ ಹೇಳುತ್ತೇನೆ.", "Paravaagilla, naanu sulabhavaagi heluttene."),
        "ta": ("பரவாயில்லை, நான் எளிமையாகச் சொல்கிறேன்.", "Paravaayillai, naan elimaiyaaga solgiren."),
        "te": ("పర్వాలేదు, నేను సులభంగా చెబుతాను.", "Parvaaledu, nenu sulabhamgaa chebutaanu."),
    },
    "emp_busy": {
        "en": ("Sure, I will keep it short.",) * 2,
        "hi": ("ज़रूर, मैं छोटा रखूँगी।", "Zaroor, main chhota rakhungi."),
        "kn": ("ಖಂಡಿತ, ನಾನು ಚಿಕ್ಕದಾಗಿ ಮುಗಿಸುತ್ತೇನೆ.", "Khanditha, naanu chikkadaagi mugisuttene."),
        "ta": ("நிச்சயமாக, சுருக்கமாக முடிக்கிறேன்.", "Nichchayamaaga, surukkamaaga mudikkiren."),
        "te": ("తప్పకుండా, చిన్నగా ముగిస్తాను.", "Tappakundaa, chinnagaa mugistaanu."),
    },
    "emp_sad": {
        "en": ("I am so sorry to hear that. We can do this another time. Would you like me to call you back later?",) * 2,
        "hi": ("यह सुनकर बहुत दुख हुआ। हम यह किसी और समय कर सकते हैं। क्या मैं आपको बाद में कॉल करूँ?",
               "Yeh sunkar bahut dukh hua. Hum yeh kisi aur samay kar sakte hain. Kya main aapko baad mein call karoon?"),
        "kn": ("ಅದನ್ನು ಕೇಳಿ ತುಂಬಾ ಬೇಸರವಾಯಿತು. ಇದನ್ನು ಬೇರೆ ಸಮಯದಲ್ಲಿ ಮಾಡಬಹುದು. ನಿಮಗೆ ಆಮೇಲೆ ಕರೆ ಮಾಡಲೇ?",
               "Adannu keli tumbaa besaravaayitu. Idannu bere samayadalli maadabahudu. Nimage aamele kare maadale?"),
        "ta": ("அதைக் கேட்டு மிகவும் வருத்தமாக இருக்கிறது. இதை வேறொரு நேரத்தில் செய்யலாம். உங்களைப் பிறகு அழைக்கட்டுமா?",
               "Adhai kettu migavum varuththamaaga irukkiradhu. Idhai veroru nerathil seyyalaam. Ungalai piragu azhaikkattumaa?"),
        "te": ("అది విని చాలా బాధగా ఉంది. దీన్ని మరో సమయంలో చేయవచ్చు. తర్వాత మీకు కాల్ చేయమంటారా?",
               "Adi vini chaalaa baadhagaa undi. Deenni maro samayamlo cheyavachchu. Tarvaata meeku call cheyamantaaraa?"),
    },
    "still_there": {
        "en": ("Are you still there? Take your time, I am listening.",) * 2,
        "hi": ("क्या आप लाइन पर हैं? आराम से बोलिए, मैं सुन रही हूँ।", "Kya aap line par hain? Aaraam se boliye, main sun rahi hoon."),
        "kn": ("ನೀವು ಲೈನ್‌ನಲ್ಲಿ ಇದ್ದೀರಾ? ಆರಾಮವಾಗಿ ಹೇಳಿ, ನಾನು ಕೇಳುತ್ತಿದ್ದೇನೆ.", "Neevu line nalli iddeeraa? Aaraamavaagi heli, naanu keluttiddene."),
        "ta": ("நீங்கள் லைனில் இருக்கிறீர்களா? நிதானமாகச் சொல்லுங்கள், நான் கேட்கிறேன்.", "Neengal linil irukkireergalaa? Nidhaanamaaga sollungal, naan ketkiren."),
        "te": ("మీరు లైన్‌లో ఉన్నారా? తీరికగా చెప్పండి, నేను వింటున్నాను.", "Meeru line lo unnaaraa? Teerikagaa cheppandi, nenu vintunnaanu."),
    },
    "options_offer": {
        "en": ("I want to make sure I help you properly. We can continue with your KYC, I can ask a staff member to call you, "
               "or I can call you back later. What would you like?",) * 2,
        "hi": ("मैं ठीक से आपकी मदद करना चाहती हूँ। हम KYC जारी रख सकते हैं, कोई कर्मचारी आपको कॉल कर सकता है, या मैं बाद में कॉल कर सकती हूँ। आप क्या चाहेंगे?",
               "Main theek se aapki madad karna chahti hoon. Hum KYC jaari rakh sakte hain, koi karmachaari aapko call kar sakta hai, ya main baad mein call kar sakti hoon. Aap kya chahenge?"),
        "kn": ("ನಿಮಗೆ ಸರಿಯಾಗಿ ಸಹಾಯ ಮಾಡಲು ಬಯಸುತ್ತೇನೆ. ನಾವು KYC ಮುಂದುವರಿಸಬಹುದು, ಸಿಬ್ಬಂದಿಯೊಬ್ಬರು ನಿಮಗೆ ಕರೆ ಮಾಡಬಹುದು, ಅಥವಾ ನಾನು ಆಮೇಲೆ ಕರೆ ಮಾಡಬಹುದು. ನಿಮಗೆ ಯಾವುದು ಬೇಕು?",
               "Nimage sariyaagi sahaaya maadalu bayasuttene. Naavu KYC munduvarisabahudu, sibbandiyobbaru nimage kare maadabahudu, athava naanu aamele kare maadabahudu. Nimage yaavudu beku?"),
        "ta": ("உங்களுக்குச் சரியாக உதவ விரும்புகிறேன். KYC-ஐத் தொடரலாம், ஊழியர் ஒருவர் உங்களை அழைக்கலாம், அல்லது நான் பிறகு அழைக்கலாம். உங்களுக்கு எது வேண்டும்?",
               "Ungalukku sariyaaga udhava virumbugiren. KYC-ai thodaralaam, oozhiyar oruvar ungalai azhaikkalaam, allathu naan piragu azhaikkalaam. Ungalukku edhu vendum?"),
        "te": ("మీకు సరిగ్గా సహాయం చేయాలనుకుంటున్నాను. మనం KYC కొనసాగించవచ్చు, సిబ్బంది ఒకరు మీకు కాల్ చేయవచ్చు, లేదా నేను తర్వాత కాల్ చేయవచ్చు. మీకు ఏది కావాలి?",
               "Meeku sariggaa sahaayam cheyaalanukuntunnaanu. Manam KYC konasaaginchavachchu, sibbandi okaru meeku call cheyavachchu, leda nenu tarvaata call cheyavachchu. Meeku edi kaavaali?"),
    },
    "continue_check_2": {
        "en": ("Shall we go back to your KYC now?",) * 2,
        "hi": ("क्या अब हम आपकी KYC पर वापस चलें?", "Kya ab hum aapki KYC par wapas chalein?"),
        "kn": ("ಈಗ ನಿಮ್ಮ KYC ಗೆ ವಾಪಸ್ ಹೋಗೋಣವೇ?", "Eega nimma KYC ge vaapas hogonave?"),
        "ta": ("இப்போது உங்கள் KYC-க்குத் திரும்பலாமா?", "Ippodhu ungal KYC-kku thirumbalaamaa?"),
        "te": ("ఇప్పుడు మీ KYC కి తిరిగి వెళ్దామా?", "Ippudu mee KYC ki tirigi veldaamaa?"),
    },
    "continue_check_3": {
        "en": ("Can we carry on from where we stopped?",) * 2,
        "hi": ("क्या हम वहीं से आगे बढ़ें जहाँ रुके थे?", "Kya hum wahin se aage badhein jahaan ruke the?"),
        "kn": ("ನಿಲ್ಲಿಸಿದ ಕಡೆಯಿಂದ ಮುಂದುವರಿಸೋಣವೇ?", "Nillisida kadeyinda munduvarisonave?"),
        "ta": ("நிறுத்திய இடத்திலிருந்து தொடரலாமா?", "Niruththiya idaththilirundhu thodaralaamaa?"),
        "te": ("ఆపిన చోటు నుండి కొనసాగిద్దామా?", "Aapina chotu nundi konasaagiddaamaa?"),
    },
    "take_your_time": {
        "en": ("No problem, take your time. Just say continue whenever you are ready.",) * 2,
        "hi": ("कोई बात नहीं, आराम से। जब तैयार हों तो 'आगे बढ़िए' कहिए।", "Koi baat nahin, aaraam se. Jab taiyaar hon to 'aage badhiye' kahiye."),
        "kn": ("ಪರವಾಗಿಲ್ಲ, ಆರಾಮವಾಗಿ. ಸಿದ್ಧರಾದಾಗ 'ಮುಂದುವರಿಸಿ' ಎಂದು ಹೇಳಿ.", "Paravaagilla, aaraamavaagi. Siddharaadaaga 'munduvarisi' endu heli."),
        "ta": ("பரவாயில்லை, நிதானமாக. தயாரானதும் 'தொடருங்கள்' என்று சொல்லுங்கள்.", "Paravaayillai, nidhaanamaaga. Thayaaraanadhum 'thodarungal' endru sollungal."),
        "te": ("పర్వాలేదు, తీరికగా. సిద్ధమైనప్పుడు 'కొనసాగించండి' అని చెప్పండి.", "Parvaaledu, teerikagaa. Siddhamainappudu 'konasaaginchandi' ani cheppandi."),
    },
    "kb_which_details": {
        "en": ("Just a few quick things: your date of birth, a 4-digit code we send by SMS, and a check of your name and address. "
               "Nothing else, and never your bank details.",) * 2,
        "hi": ("बस कुछ छोटी बातें: आपकी जन्म तिथि, SMS से भेजा गया 4 अंकों का कोड, और आपके नाम व पते की जाँच। इसके अलावा कुछ नहीं, और बैंक की जानकारी कभी नहीं।",
               "Bas kuch chhoti baatein: aapki janm tithi, SMS se bheja gaya 4 ankon ka code, aur aapke naam va pate ki jaanch. Iske alaawa kuch nahin, aur bank ki jaankari kabhi nahin."),
        "kn": ("ಕೆಲವೇ ಸಣ್ಣ ವಿಷಯಗಳು: ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕ, SMS ಮೂಲಕ ಕಳುಹಿಸುವ 4 ಅಂಕೆಯ ಕೋಡ್, ಮತ್ತು ನಿಮ್ಮ ಹೆಸರು ಹಾಗೂ ವಿಳಾಸದ ಪರಿಶೀಲನೆ. ಇನ್ನೇನೂ ಇಲ್ಲ, ಬ್ಯಾಂಕ್ ವಿವರಗಳನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ.",
               "Kelave sanna vishayagalu: nimma huttida dinaanka, SMS moolaka kaluhisuva 4 ankeya code, mattu nimma hesaru haagoo vilaasada parisheelane. Innenoo illa, bank vivaragalannu endigu keluvudilla."),
        "ta": ("சில சிறிய விஷயங்கள் மட்டும்: உங்கள் பிறந்த தேதி, SMS-இல் அனுப்பும் 4 இலக்கக் குறியீடு, மற்றும் உங்கள் பெயர், முகவரி சரிபார்ப்பு. வேறு எதுவும் இல்லை, வங்கி விவரங்களை ஒருபோதும் கேட்க மாட்டோம்.",
               "Sila siriya vishayangal mattum: ungal pirandha thethi, SMS-il anuppum 4 ilakka kuriyeedu, matrum ungal peyar, mugavari saripaarppu. Veru edhuvum illai, vangi vivarangalai orupothum ketka maattom."),
        "te": ("కొన్ని చిన్న విషయాలు మాత్రమే: మీ పుట్టిన తేదీ, SMS ద్వారా పంపే 4 అంకెల కోడ్, మరియు మీ పేరు, చిరునామా తనిఖీ. ఇంకేమీ లేదు, బ్యాంక్ వివరాలు ఎప్పుడూ అడగము.",
               "Konni chinna vishayaalu maatrame: mee puttina tedee, SMS dwaaraa pampe 4 ankela code, mariyu mee peru, chirunaamaa tanikhee. Inkemee ledu, bank vivaraalu eppudoo adagamu."),
    },
    "kb_why_kyc": {
        "en": ("Financial companies have to keep customer details up to date under KYC rules. It keeps your account active and safe from misuse.",) * 2,
        "hi": ("KYC नियमों के तहत वित्तीय कंपनियों को ग्राहकों की जानकारी अपडेट रखनी होती है। इससे आपका खाता चालू और सुरक्षित रहता है।",
               "KYC niyamon ke tahat vittiya companiyon ko graahakon ki jaankari update rakhni hoti hai. Isse aapka khaata chaalu aur surakshit rehta hai."),
        "kn": ("KYC ನಿಯಮಗಳ ಪ್ರಕಾರ ಹಣಕಾಸು ಸಂಸ್ಥೆಗಳು ಗ್ರಾಹಕರ ವಿವರಗಳನ್ನು ನವೀಕರಿಸಿ ಇಡಬೇಕು. ಇದರಿಂದ ನಿಮ್ಮ ಖಾತೆ ಚಾಲ್ತಿಯಲ್ಲಿ ಮತ್ತು ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ.",
               "KYC niyamagala prakaara hanakaasu samsthegalu graahakara vivaragalannu naveekarisi idabeku. Idarinda nimma khaate chaaltiyalli mattu surakshitavaagiruttade."),
        "ta": ("KYC விதிகளின்படி நிதி நிறுவனங்கள் வாடிக்கையாளர் விவரங்களைப் புதுப்பித்து வைக்க வேண்டும். இதனால் உங்கள் கணக்கு செயலிலும் பாதுகாப்பாகவும் இருக்கும்.",
               "KYC vidhigalinpadi nidhi niruvanangal vaadikkaiyaalar vivarangalai pudhuppiththu vaikka vendum. Idhanaal ungal kanakku seyalilum paadhukaappaagavum irukkum."),
        "te": ("KYC నిబంధనల ప్రకారం ఆర్థిక సంస్థలు కస్టమర్ వివరాలను తాజాగా ఉంచాలి. దీని వల్ల మీ ఖాతా చురుకుగా, సురక్షితంగా ఉంటుంది.",
               "KYC nibandhanala prakaaram aarthika samsthalu customer vivaraalanu taajaagaa unchaali. Deeni valla mee khaataa churukugaa, surakshitamgaa untundi."),
    },
    "kb_if_not_done": {
        "en": ("If the details are not confirmed, your account may be put on hold until they are updated. It only takes about two minutes now.",) * 2,
        "hi": ("अगर जानकारी की पुष्टि नहीं होती, तो अपडेट होने तक खाता रोका जा सकता है। अभी इसमें सिर्फ़ दो मिनट लगेंगे।",
               "Agar jaankari ki pushti nahin hoti, to update hone tak khaata roka ja sakta hai. Abhi ismein sirf do minute lagenge."),
        "kn": ("ವಿವರಗಳು ದೃಢೀಕರಣವಾಗದಿದ್ದರೆ, ನವೀಕರಿಸುವವರೆಗೆ ಖಾತೆಯನ್ನು ತಡೆಹಿಡಿಯಬಹುದು. ಈಗ ಕೇವಲ ಎರಡು ನಿಮಿಷ ಬೇಕು.",
               "Vivaragalu dhrudheekaranavaagadiddare, naveekarisuvavarege khaateyannu tadehidiyabahudu. Eega keval eradu nimisha beku."),
        "ta": ("விவரங்கள் உறுதிப்படுத்தப்படாவிட்டால், புதுப்பிக்கும் வரை கணக்கு நிறுத்தி வைக்கப்படலாம். இப்போது இரண்டு நிமிடங்கள் மட்டுமே ஆகும்.",
               "Vivarangal urudhippaduththappadaavittaal, pudhuppikkum varai kanakku niruththi vaikkappadalaam. Ippodhu irandu nimidangal mattume aagum."),
        "te": ("వివరాలు నిర్ధారించకపోతే, నవీకరించే వరకు ఖాతా నిలిపివేయబడవచ్చు. ఇప్పుడు కేవలం రెండు నిమిషాలు పడుతుంది.",
               "Vivaraalu nirdhaarinchakapote, naveekarinche varaku khaataa nilipiveyabadavachchu. Ippudu kevalam rendu nimishaalu padutundi."),
    },
    "kb_cost": {
        "en": ("There is no charge at all. We will never ask you to pay anything on this call.",) * 2,
        "hi": ("इसका कोई शुल्क नहीं है। इस कॉल पर हम आपसे कभी कोई पैसा नहीं माँगेंगे।", "Iska koi shulk nahin hai. Is call par hum aapse kabhi koi paisa nahin maangenge."),
        "kn": ("ಇದಕ್ಕೆ ಯಾವುದೇ ಶುಲ್ಕವಿಲ್ಲ. ಈ ಕರೆಯಲ್ಲಿ ನಾವು ಎಂದಿಗೂ ಹಣ ಕೇಳುವುದಿಲ್ಲ.", "Idakke yaavude shulkavilla. Ee kareyalli naavu endigu hana keluvudilla."),
        "ta": ("இதற்கு எந்தக் கட்டணமும் இல்லை. இந்த அழைப்பில் நாங்கள் ஒருபோதும் பணம் கேட்க மாட்டோம்.", "Idharku endha kattanamum illai. Indha azhaippil naangal orupothum panam ketka maattom."),
        "te": ("దీనికి ఎలాంటి రుసుము లేదు. ఈ కాల్‌లో మేము ఎప్పుడూ డబ్బు అడగము.", "Deeniki elaanti rusumu ledu. Ee call lo memu eppudoo dabbu adagamu."),
    },
    "kb_number_source": {
        "en": ("This is the mobile number registered with your {business} account.",) * 2,
        "hi": ("यह वही मोबाइल नंबर है जो आपके {business} खाते में रजिस्टर्ड है।", "Yeh wahi mobile number hai jo aapke {business} khaate mein registered hai."),
        "kn": ("ಇದು ನಿಮ್ಮ {business} ಖಾತೆಯಲ್ಲಿ ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ.", "Idu nimma {business} khaateyalli nondaayita mobile sankhye."),
        "ta": ("இது உங்கள் {business} கணக்கில் பதிவு செய்யப்பட்ட மொபைல் எண்.", "Idhu ungal {business} kanakkil pathivu seyyappatta mobile en."),
        "te": ("ఇది మీ {business} ఖాతాలో నమోదైన మొబైల్ నంబర్.", "Idi mee {business} khaataalo namodaina mobile number."),
    },
    "kb_branch": {
        "en": ("Yes, you can also visit the branch with your ID proof. This call just saves you the trip.",) * 2,
        "hi": ("जी हाँ, आप पहचान पत्र लेकर शाखा भी जा सकते हैं। यह कॉल बस आपका आना-जाना बचाती है।", "Ji haan, aap pehchaan patra lekar shaakha bhi ja sakte hain. Yeh call bas aapka aana-jaana bachaati hai."),
        "kn": ("ಹೌದು, ಗುರುತಿನ ಚೀಟಿಯೊಂದಿಗೆ ಶಾಖೆಗೂ ಬರಬಹುದು. ಈ ಕರೆ ನಿಮ್ಮ ಓಡಾಟವನ್ನು ಉಳಿಸುತ್ತದೆ.", "Houdu, gurutina cheetiyondige shaakhegoo barabahudu. Ee kare nimma odaatavannu ulisuttade."),
        "ta": ("ஆமாம், அடையாளச் சான்றுடன் கிளைக்கும் வரலாம். இந்த அழைப்பு உங்கள் அலைச்சலைச் சேமிக்கிறது.", "Aamaam, adaiyaala saandrudan kilaikkum varalaam. Indha azhaippu ungal alaichchalai semikkiradhu."),
        "te": ("అవును, గుర్తింపు పత్రంతో బ్రాంచ్‌కి కూడా రావచ్చు. ఈ కాల్ మీ ప్రయాణాన్ని ఆదా చేస్తుంది.", "Avunu, gurtimpu patramto branch ki kooda raavachchu. Ee call mee prayaanaanni aadaa chestundi."),
    },
    "kb_data_safety": {
        "en": ("Your details stay only with {business}, they are stored encrypted, and the recording is deleted after the retention period.",) * 2,
        "hi": ("आपकी जानकारी सिर्फ़ {business} के पास रहती है, एन्क्रिप्ट करके रखी जाती है, और तय समय के बाद रिकॉर्डिंग मिटा दी जाती है।",
               "Aapki jaankari sirf {business} ke paas rehti hai, encrypt karke rakhi jaati hai, aur tay samay ke baad recording mita di jaati hai."),
        "kn": ("ನಿಮ್ಮ ವಿವರಗಳು {business} ಬಳಿ ಮಾತ್ರ ಇರುತ್ತವೆ, ಎನ್‌ಕ್ರಿಪ್ಟ್ ಮಾಡಿ ಇಡಲಾಗುತ್ತದೆ, ಮತ್ತು ನಿಗದಿತ ಅವಧಿಯ ನಂತರ ರೆಕಾರ್ಡಿಂಗ್ ಅಳಿಸಲಾಗುತ್ತದೆ.",
               "Nimma vivaragalu {business} bali maatra iruttave, encrypt maadi idalaaguttade, mattu nigadita avadhiya nantara recording alisalaaguttade."),
        "ta": ("உங்கள் விவரங்கள் {business} இடம் மட்டுமே இருக்கும், மறைகுறியாக்கம் செய்து வைக்கப்படும், குறிப்பிட்ட காலத்துக்குப் பிறகு பதிவு நீக்கப்படும்.",
               "Ungal vivarangal {business} idam mattume irukkum, maraikuriyaakkam seydhu vaikkappadum, kurippitta kaalaththukku piragu pathivu neekkappadum."),
        "te": ("మీ వివరాలు {business} దగ్గర మాత్రమే ఉంటాయి, ఎన్‌క్రిప్ట్ చేసి ఉంచబడతాయి, నిర్ణీత కాలం తర్వాత రికార్డింగ్ తొలగించబడుతుంది.",
               "Mee vivaraalu {business} daggara maatrame untaayi, encrypt chesi unchabadataayi, nirneeta kaalam tarvaata recording tolaginchabadutundi."),
    },
    "kb_sms_code": {
        "en": ("The code is a 4-digit number in an SMS from {business}, sent during this call. It only proves this phone is yours. "
               "If it has not arrived, please wait a few seconds.",) * 2,
        "hi": ("कोड {business} के SMS में 4 अंकों का नंबर है, जो इसी कॉल के दौरान भेजा जाता है। इससे बस यह पता चलता है कि यह फ़ोन आपका है। अगर नहीं आया है, तो कुछ सेकंड रुकिए।",
               "Code {business} ke SMS mein 4 ankon ka number hai, jo isi call ke dauraan bheja jaata hai. Isse bas yeh pata chalta hai ki yeh phone aapka hai. Agar nahin aaya hai, to kuch second rukiye."),
        "kn": ("ಕೋಡ್ ಎಂದರೆ ಈ ಕರೆಯ ಸಮಯದಲ್ಲಿ {business} ನಿಂದ ಬರುವ SMS ನಲ್ಲಿರುವ 4 ಅಂಕೆಯ ಸಂಖ್ಯೆ. ಈ ಫೋನ್ ನಿಮ್ಮದೇ ಎಂದು ಅದು ತೋರಿಸುತ್ತದೆ. ಇನ್ನೂ ಬಂದಿಲ್ಲದಿದ್ದರೆ, ಕೆಲವು ಸೆಕೆಂಡು ಕಾಯಿರಿ.",
               "Code endare ee kareya samayadalli {business} ninda baruva SMS nalliruva 4 ankeya sankhye. Ee phone nimmade endu adu toruttade. Innoo bandilladiddare, kelavu second kaayiri."),
        "ta": ("குறியீடு என்பது இந்த அழைப்பின் போது {business} அனுப்பும் SMS-இல் உள்ள 4 இலக்க எண். இந்த போன் உங்களுடையது என்பதை அது காட்டுகிறது. இன்னும் வரவில்லை என்றால், சில வினாடிகள் காத்திருங்கள்.",
               "Kuriyeedu enbadhu indha azhaippin pothu {business} anuppum SMS-il ulla 4 ilakka en. Indha phone ungaludaiyadhu enbadhai adhu kaattugiradhu. Innum varavillai endraal, sila vinaadigal kaaththirungal."),
        "te": ("కోడ్ అంటే ఈ కాల్ సమయంలో {business} నుండి వచ్చే SMS లోని 4 అంకెల నంబర్. ఈ ఫోన్ మీదేనని అది చూపిస్తుంది. ఇంకా రాకపోతే, కొన్ని సెకన్లు ఆగండి.",
               "Code ante ee call samayamlo {business} nundi vachche SMS loni 4 ankela number. Ee phone meedenani adi choopistundi. Inkaa raakapote, konni secondlu aagandi."),
    },
    "kb_how_are_you": {
        "en": ("I am doing well, thank you for asking!",) * 2,
        "hi": ("मैं ठीक हूँ, पूछने के लिए धन्यवाद!", "Main theek hoon, poochhne ke liye dhanyavaad!"),
        "kn": ("ನಾನು ಚೆನ್ನಾಗಿದ್ದೇನೆ, ಕೇಳಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು!", "Naanu chennaagiddene, keliddakke dhanyavaadagalu!"),
        "ta": ("நான் நன்றாக இருக்கிறேன், கேட்டதற்கு நன்றி!", "Naan nandraaga irukkiren, kettadharku nandri!"),
        "te": ("నేను బాగున్నాను, అడిగినందుకు ధన్యవాదాలు!", "Nenu baagunnaanu, adiginanduku dhanyavaadaalu!"),
    },
    "kb_thanks": {
        "en": ("You are most welcome!",) * 2,
        "hi": ("आपका स्वागत है!", "Aapka swaagat hai!"),
        "kn": ("ಪರವಾಗಿಲ್ಲ, ಸಂತೋಷ!", "Paravaagilla, santosha!"),
        "ta": ("பரவாயில்லை, மகிழ்ச்சி!", "Paravaayillai, magizhchi!"),
        "te": ("పర్వాలేదు, సంతోషం!", "Parvaaledu, santosham!"),
    },
    "kb_time": {
        "en": ("It is {value} right now.",) * 2,
        "hi": ("अभी समय है {value}।", "Abhi samay hai {value}."),
        "kn": ("ಈಗ ಸಮಯ {value}.", "Eega samaya {value}."),
        "ta": ("இப்போது நேரம் {value}.", "Ippodhu neram {value}."),
        "te": ("ఇప్పుడు సమయం {value}.", "Ippudu samayam {value}."),
    },
    "kb_unknown": {
        "en": ("That is a good question, but I cannot look that up on this call. I am only here to help with your KYC today.",) * 2,
        "hi": ("अच्छा सवाल है, पर इस कॉल पर मैं यह देख नहीं सकती। आज मैं सिर्फ़ आपकी KYC में मदद के लिए हूँ।",
               "Achha sawaal hai, par is call par main yeh dekh nahin sakti. Aaj main sirf aapki KYC mein madad ke liye hoon."),
        "kn": ("ಒಳ್ಳೆಯ ಪ್ರಶ್ನೆ, ಆದರೆ ಈ ಕರೆಯಲ್ಲಿ ನಾನು ಅದನ್ನು ನೋಡಲು ಆಗುವುದಿಲ್ಲ. ಇವತ್ತು ನಾನು ನಿಮ್ಮ KYC ಗೆ ಸಹಾಯ ಮಾಡಲು ಮಾತ್ರ ಇದ್ದೇನೆ.",
               "Olleya prashne, aadare ee kareyalli naanu adannu nodalu aaguvudilla. Ivattu naanu nimma KYC ge sahaaya maadalu maatra iddene."),
        "ta": ("நல்ல கேள்வி, ஆனால் இந்த அழைப்பில் அதைப் பார்க்க முடியாது. இன்று உங்கள் KYC-க்கு உதவ மட்டுமே இருக்கிறேன்.",
               "Nalla kelvi, aanaal indha azhaippil adhai paarkka mudiyaadhu. Indru ungal KYC-kku udhava mattume irukkiren."),
        "te": ("మంచి ప్రశ్న, కానీ ఈ కాల్‌లో నేను దాన్ని చూడలేను. ఈరోజు నేను మీ KYC కి సహాయం చేయడానికి మాత్రమే ఉన్నాను.",
               "Manchi prashna, kaanee ee call lo nenu daanni choodalenu. Eeroju nenu mee KYC ki sahaayam cheyadaaniki maatrame unnaanu."),
    },
}

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई",
           "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "kn": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ",
           "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை",
           "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
    "te": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై",
           "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"],
}


# ---- the languages in server/langs/ (one reviewable file each) are merged in here
from . import langs as _langs  # noqa: E402

for _m in _langs.MODULES:
    LANG_NAMES[_m.CODE] = _m.NAME
    SPEECH_LOCALES[_m.CODE] = _m.LOCALE
    REVIEW[_m.CODE] = _m.REVIEW
    MONTHS[_m.CODE] = _m.MONTHS
    for _k in P:
        P[_k][_m.CODE] = _m.LINES[_k]
LANGS = LANGS + _langs.CODES
NATIVE_NAMES = {"en": "English", "hi": "हिन्दी", "kn": "ಕನ್ನಡ", "ta": "தமிழ்", "te": "తెలుగు",
                **{_m.CODE: _m.NATIVE_NAME for _m in _langs.MODULES}}
SARVAM_CODES = {**SPEECH_LOCALES, **{_m.CODE: _m.SARVAM_CODE for _m in _langs.MODULES}}


_SENTENCE = re.compile(r"(?<=[.?!।])\s+")
TEXT_KEYS = ("text", "roman", "en")


def _clauses(text: str, roman: str, en: str) -> list[dict]:
    """Split one line into sentence-sized clauses, aligned across native/roman/English.

    Clauses are the unit of barge-in resume: if the customer interrupts, Astra
    replays the clause that was cut from its start, never a fragment of it. If
    the three versions don't have the same number of sentences, the whole line
    is one clause (safe: a complete statement is always replayed).
    """
    parts = [_SENTENCE.split(t.strip()) for t in (text, roman, en)]
    if len({len(p) for p in parts}) != 1:
        return [{"text": text, "roman": roman, "en": en}]
    return [{"text": a, "roman": b, "en": c} for a, b, c in zip(*parts)]


def line(key: str, lang: str, **kw) -> dict:
    """Return {'text', 'roman', 'en', 'clauses', 'src'} for one prompt key, with values filled in.

    `value` may be a dict {lang: str, 'roman': str} for language-aware values
    such as dates; plain strings are used as-is. `clauses` are the sentence-level
    pieces (each tagged with `src`, the index of the line it came from) and `src`
    lists the (key, value) of each line, so an interrupted utterance can be
    regenerated in another language when the customer switches mid-digression.
    """
    lang = lang if lang in LANGS else "en"
    native, roman = P[key][lang]
    en = P[key]["en"][0]
    v = kw.pop("value", "")
    kw.setdefault("retention", 180)
    kw.setdefault("grievance", "the number in our SMS")
    if isinstance(v, dict):
        v_native, v_roman, v_en = v.get(lang, v["en"]), v.get("roman", v["en"]), v["en"]
    else:
        v_native = v_roman = v_en = v
    out = {
        "text": native.format(value=v_native, **kw),
        "roman": roman.format(value=v_roman, **kw),
        "en": en.format(value=v_en, **kw),
    }
    out["clauses"] = [{**c, "src": 0} for c in _clauses(out["text"], out["roman"], out["en"])]
    out["src"] = [{"key": key, "value": v}]
    return out


def join(*parts: dict) -> dict:
    """Concatenate several `line()` results into one utterance (clauses and sources too)."""
    out = {k: " ".join(p[k] for p in parts if p.get(k)) for k in TEXT_KEYS}
    out["clauses"], out["src"] = [], []
    for p in parts:
        base = len(out["src"])
        out["clauses"] += [{**c, "src": c["src"] + base} for c in p.get("clauses", [])]
        out["src"] += p.get("src", [])
    return out


def free(text: str, roman: str | None = None, en: str | None = None) -> dict:
    """An utterance that is not a reviewed prompt line (written live by the conversation model)."""
    roman = roman or text
    en = en or text
    return {"text": text, "roman": roman, "en": en,
            "clauses": [{**c, "src": 0} for c in _clauses(text, roman, en)],
            "src": [{"key": "_free", "value": ""}]}


def from_clauses(clauses: list[dict], src: list[dict]) -> dict:
    """Rebuild an utterance from a slice of clauses (used to resume after an interruption)."""
    used = sorted({c["src"] for c in clauses})
    remap = {old: new for new, old in enumerate(used)}
    return {
        **{k: " ".join(c[k] for c in clauses) for k in TEXT_KEYS},
        "clauses": [{**c, "src": remap[c["src"]]} for c in clauses],
        "src": [src[i] for i in used],
    }


def format_date(day: int, month: int, year: int) -> dict:
    """Language-aware spoken date, e.g. {'en': '15 March 1990', 'kn': '15 ಮಾರ್ಚ್ 1990'}."""
    out = {lang: f"{day} {MONTHS[lang][month - 1]} {year}" for lang in LANGS}
    out["roman"] = out["en"]
    return out


def review_sheet() -> list[dict]:
    """Every line in every language, safety lines first, for native-speaker sign-off."""
    keys = list(SAFETY_KEYS) + [k for k in P if k not in SAFETY_KEYS]
    rows = []
    for k in keys:
        for lang in LANGS:
            native, roman = P[k][lang]
            rows.append({"key": k, "lang": lang, "safety": k in SAFETY_KEYS, "native": native,
                         "roman": roman, "english": P[k]["en"][0], "status": REVIEW[lang]})
    return rows
