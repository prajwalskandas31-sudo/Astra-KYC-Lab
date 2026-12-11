# Native-speaker language review

**Status: not yet reviewed.** No Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Gujarati, Malayalam, Punjabi or Odia line
has been checked by a native speaker. Tamil and Telugu are newer, and Marathi, Bengali, Gujarati, Malayalam, Punjabi and
Odia are newest of all (drafted, never reviewed): they need the most careful check. Do not use a language with real customers until its
safety lines below are signed off.

## How to review

1. One reviewer per language: a native speaker who did not write the lines, ideally someone who has done customer calls in that language.
2. For each line, check: (a) the meaning matches the English exactly (especially *never ask for bank OTP / PIN*, *you can stop any time*, the purpose, retention period and grievance contact); (b) it sounds natural and polite when **spoken** to an older, rural customer; (c) numbers, dates and the business name read correctly.
3. Listen to it too: start a call in that language (Edge has natural voices for most of them; Odia may fall back to the romanised line) and check the spoken version, including the romanised fallback.
4. Write the fix in the *Suggested text* column, then a developer updates `astra-voice/server/prompts.py` (or, for Marathi, Bengali, Gujarati, Malayalam, Punjabi and Odia, that language's file in `astra-voice/server/langs/`) and sets `REVIEW[lang]` / `REVIEW` to `"reviewed by <name>, <date>"`.

Placeholders: `{business}` company name · `{name}` customer name · `{retention}` days · `{grievance}` grievance contact.
The complete list of every line is on the **Admin → Language review** page in the app.

## Hindi (hi): safety and consent lines

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | आपकी सुरक्षा के लिए: हम आपसे कभी बैंक OTP, PIN, पासवर्ड या पूरा कार्ड नंबर नहीं माँगेंगे। हम सिर्फ़ वही {business} कॉल कोड पूछेंगे जो इसी कॉल के दौरान भेजा जाएगा। आप कभी भी कॉल काट सकते हैं और हमारे SMS वाले नंबर पर वापस कॉल कर सकते हैं, या किसी इंसान से बात करने को कह सकते हैं। | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | यह कॉल रिकॉर्ड की जा रही है। उद्देश्य: {business} के लिए आपकी KYC जानकारी की पुष्टि करना। हम रिकॉर्डिंग {retention} दिन तक रखते हैं, फिर उसे मिटा देते हैं। शिकायत के लिए हमारे शिकायत अधिकारी से {grievance} पर संपर्क करें। आप कभी भी 'बंद करो' कहकर कॉल रोक सकते हैं। आप 'धीरे बोलिए' या 'बाद में कॉल करो' भी कह सकते हैं। | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | क्या आप इस रिकॉर्ड की जा रही कॉल को जारी रखने के लिए सहमत हैं? कृपया हाँ या ना बोलिए। | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | मैंने अभी आपके रजिस्टर्ड मोबाइल नंबर पर {business} का 4 अंकों का कॉल कोड SMS से भेजा है। कृपया वे 4 अंक मुझे पढ़कर सुनाइए। | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | क्या इस कॉल पर कोई आपकी मदद कर रहा है, जैसे परिवार का कोई सदस्य? कृपया हाँ या ना बोलिए। | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | धन्यवाद। मदद करने वाले कॉल पर रह सकते हैं, लेकिन जवाब {name} जी को ही देने होंगे। हम {name} जी के रजिस्टर्ड फ़ोन पर एक कोड भी भेजेंगे। | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ठीक है, मैंने कॉल रोक दी है। अब कुछ नहीं पूछा जाएगा। धन्यवाद, नमस्ते। | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Kannada (kn): safety and consent lines

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | ನಿಮ್ಮ ಸುರಕ್ಷತೆಗಾಗಿ: ನಾವು ನಿಮ್ಮ ಬ್ಯಾಂಕ್ OTP, PIN, ಪಾಸ್‌ವರ್ಡ್ ಅಥವಾ ಪೂರ್ಣ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ. ಈ ಕರೆಯ ಸಮಯದಲ್ಲಿ ನಾವು ಕಳುಹಿಸುವ {business} ಕರೆ ಕೋಡ್ ಅನ್ನು ಮಾತ್ರ ಕೇಳುತ್ತೇವೆ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಕರೆ ಕಡಿತಗೊಳಿಸಿ, ನಮ್ಮ SMS ನಲ್ಲಿರುವ ಸಂಖ್ಯೆಗೆ ಮರಳಿ ಕರೆ ಮಾಡಬಹುದು, ಅಥವಾ ವ್ಯಕ್ತಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಕೇಳಬಹುದು. | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | ಈ ಕರೆಯನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ. ಉದ್ದೇಶ: {business} ಗಾಗಿ ನಿಮ್ಮ KYC ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸುವುದು. ನಾವು ರೆಕಾರ್ಡಿಂಗ್ ಅನ್ನು {retention} ದಿನಗಳವರೆಗೆ ಇಟ್ಟುಕೊಂಡು ನಂತರ ಅಳಿಸುತ್ತೇವೆ. ದೂರುಗಳಿಗಾಗಿ ನಮ್ಮ ಕುಂದುಕೊರತೆ ಅಧಿಕಾರಿಯನ್ನು {grievance} ನಲ್ಲಿ ಸಂಪರ್ಕಿಸಿ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ 'ನಿಲ್ಲಿಸಿ' ಎಂದು ಹೇಳಿ ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಬಹುದು. 'ನಿಧಾನವಾಗಿ' ಅಥವಾ 'ಆಮೇಲೆ ಕರೆ ಮಾಡಿ' ಎಂದೂ ಹೇಳಬಹುದು. | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | ಈ ರೆಕಾರ್ಡ್ ಆಗುತ್ತಿರುವ ಕರೆಯನ್ನು ಮುಂದುವರಿಸಲು ನೀವು ಒಪ್ಪುತ್ತೀರಾ? ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ. | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | ನಿಮ್ಮ ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಗೆ {business} ನಿಂದ 4 ಅಂಕೆಯ ಕರೆ ಕೋಡ್ ಅನ್ನು SMS ಮೂಲಕ ಈಗ ಕಳುಹಿಸಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಆ 4 ಅಂಕೆಗಳನ್ನು ಓದಿ ಹೇಳಿ. | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | ಈ ಕರೆಯಲ್ಲಿ ಯಾರಾದರೂ ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತಿದ್ದಾರಾ, ಉದಾಹರಣೆಗೆ ಕುಟುಂಬದವರು? ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ. | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | ಧನ್ಯವಾದಗಳು. ಸಹಾಯ ಮಾಡುವವರು ಕರೆಯಲ್ಲಿ ಇರಬಹುದು, ಆದರೆ ಉತ್ತರಗಳನ್ನು {name} ಅವರೇ ಕೊಡಬೇಕು. {name} ಅವರ ನೋಂದಾಯಿತ ಫೋನ್‌ಗೆ ಒಂದು ಕೋಡ್ ಕೂಡ ಕಳುಹಿಸುತ್ತೇವೆ. | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ಸರಿ, ಕರೆಯನ್ನು ನಿಲ್ಲಿಸಿದ್ದೇನೆ. ಇನ್ನೇನೂ ಕೇಳುವುದಿಲ್ಲ. ಧನ್ಯವಾದಗಳು. | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Tamil (ta): safety and consent lines

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | உங்கள் பாதுகாப்புக்காக: வங்கி OTP, PIN, கடவுச்சொல் அல்லது முழு கார்டு எண்ணை நாங்கள் ஒருபோதும் கேட்க மாட்டோம். இந்த அழைப்பின் போது நாங்கள் அனுப்பும் {business} அழைப்புக் குறியீட்டை மட்டுமே கேட்போம். எப்போது வேண்டுமானாலும் அழைப்பைத் துண்டித்து, எங்கள் SMS-இல் உள்ள எண்ணுக்கு மீண்டும் அழைக்கலாம், அல்லது ஒரு நபரிடம் பேசக் கேட்கலாம். | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | இந்த அழைப்பு பதிவு செய்யப்படுகிறது. நோக்கம்: {business} க்காக உங்கள் KYC விவரங்களை உறுதிப்படுத்துவது. பதிவை {retention} நாட்கள் வைத்திருந்து பின்னர் நீக்குவோம். புகார்களுக்கு எங்கள் குறைதீர் அலுவலரை {grievance} இல் தொடர்பு கொள்ளுங்கள். எப்போது வேண்டுமானாலும் 'நிறுத்துங்கள்' என்று சொல்லி அழைப்பை நிறுத்தலாம். 'மெதுவாக' அல்லது 'பிறகு அழையுங்கள்' என்றும் சொல்லலாம். | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | பதிவு செய்யப்படும் இந்த அழைப்பைத் தொடர நீங்கள் ஒப்புக்கொள்கிறீர்களா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள். | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | உங்கள் பதிவு செய்த மொபைல் எண்ணுக்கு {business} இலிருந்து 4 இலக்க அழைப்புக் குறியீட்டை SMS மூலம் இப்போது அனுப்பியுள்ளேன். அந்த 4 இலக்கங்களைப் படித்துச் சொல்லுங்கள். | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | இந்த அழைப்பில் குடும்ப உறுப்பினர் போல யாராவது உங்களுக்கு உதவுகிறார்களா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள். | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | நன்றி. உதவுபவர் அழைப்பில் இருக்கலாம், ஆனால் பதில்களை {name} அவர்களே சொல்ல வேண்டும். {name} அவர்களின் பதிவு செய்த தொலைபேசிக்கு ஒரு குறியீட்டையும் அனுப்புவோம். | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | சரி, அழைப்பை நிறுத்திவிட்டேன். இனி எதுவும் கேட்கப்படாது. நன்றி. வணக்கம். | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Telugu (te): safety and consent lines

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | మీ భద్రత కోసం: మేము ఎప్పుడూ బ్యాంక్ OTP, PIN, పాస్‌వర్డ్ లేదా పూర్తి కార్డ్ నంబర్ అడగము. ఈ కాల్ సమయంలో మేము పంపే {business} కాల్ కోడ్ మాత్రమే అడుగుతాము. మీరు ఎప్పుడైనా కాల్ కట్ చేసి, మా SMS లోని నంబర్‌కు తిరిగి కాల్ చేయవచ్చు, లేదా ఒక వ్యక్తితో మాట్లాడాలని అడగవచ్చు. | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | ఈ కాల్ రికార్డ్ చేయబడుతోంది. ఉద్దేశ్యం: {business} కోసం మీ KYC వివరాలను నిర్ధారించడం. రికార్డింగ్‌ను {retention} రోజులు ఉంచి, తర్వాత తొలగిస్తాము. ఫిర్యాదుల కోసం మా ఫిర్యాదుల అధికారిని {grievance} లో సంప్రదించండి. మీరు ఎప్పుడైనా 'ఆపండి' అని చెప్పి కాల్ ఆపవచ్చు. 'నెమ్మదిగా' లేదా 'తర్వాత కాల్ చేయండి' అని కూడా చెప్పవచ్చు. | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | రికార్డ్ అవుతున్న ఈ కాల్‌ను కొనసాగించడానికి మీరు అంగీకరిస్తారా? దయచేసి అవును లేదా కాదు అని చెప్పండి. | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | మీ నమోదు చేసిన మొబైల్ నంబర్‌కు {business} నుండి 4 అంకెల కాల్ కోడ్‌ను SMS ద్వారా ఇప్పుడే పంపాను. దయచేసి ఆ 4 అంకెలను చదివి చెప్పండి. | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | ఈ కాల్‌లో కుటుంబ సభ్యులు వంటి ఎవరైనా మీకు సహాయం చేస్తున్నారా? దయచేసి అవును లేదా కాదు అని చెప్పండి. | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | ధన్యవాదాలు. సహాయం చేసేవారు కాల్‌లో ఉండవచ్చు, కానీ సమాధానాలు {name} గారే చెప్పాలి. {name} గారి నమోదు చేసిన ఫోన్‌కు ఒక కోడ్ కూడా పంపుతాము. | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | సరే, కాల్ ఆపేశాను. ఇంకేమీ అడగను. ధన్యవాదాలు. నమస్కారం. | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Marathi (mr): safety and consent lines

File: `astra-voice/server/langs/mr.py`. This file also holds the words Astra understands in Marathi (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | तुमच्या सुरक्षिततेसाठी: आम्ही तुमच्याकडे कधीही बँक OTP, PIN, पासवर्ड किंवा पूर्ण कार्ड नंबर मागणार नाही. आम्ही फक्त या कॉलदरम्यान पाठवलेला {business} कॉल कोड विचारू. तुम्ही कधीही कॉल कट करून आमच्या SMS मधील नंबरवर परत कॉल करू शकता, किंवा एखाद्या व्यक्तीशी बोलायला सांगू शकता. | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | हा कॉल रेकॉर्ड केला जात आहे. उद्देश: {business} साठी तुमच्या KYC तपशिलांची पुष्टी करणे. आम्ही रेकॉर्डिंग {retention} दिवस ठेवतो आणि नंतर ती हटवतो. तक्रारीसाठी आमच्या तक्रार अधिकाऱ्यांशी {grievance} वर संपर्क साधा. तुम्ही कधीही 'बंद करा' म्हणून कॉल थांबवू शकता. तुम्ही 'हळू बोला' किंवा 'नंतर कॉल करा' असेही म्हणू शकता. | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | रेकॉर्ड होत असलेला हा कॉल पुढे सुरू ठेवायला तुमची संमती आहे का? कृपया हो किंवा नाही सांगा. | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | मी आत्ताच तुमच्या नोंदणीकृत मोबाइल नंबरवर {business} कडून 4 अंकी कॉल कोड असलेला SMS पाठवला आहे. कृपया ते 4 अंक मला वाचून दाखवा. | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | या कॉलवर कुटुंबातील कोणी तुम्हाला मदत करत आहे का? कृपया हो किंवा नाही सांगा. | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | धन्यवाद. मदत करणारी व्यक्ती कॉलवर राहू शकते, पण उत्तरे {name} यांनीच द्यायला हवीत. आम्ही {name} यांच्या नोंदणीकृत फोनवर एक कोडही पाठवू. | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ठीक आहे, मी कॉल थांबवला आहे. आता काहीही विचारले जाणार नाही. धन्यवाद. नमस्कार. | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Bengali (bn): safety and consent lines

File: `astra-voice/server/langs/bn.py`. This file also holds the words Astra understands in Bengali (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | আপনার নিরাপত্তার জন্য: আমরা কখনও ব্যাঙ্কের OTP, PIN, পাসওয়ার্ড বা পুরো কার্ড নম্বর চাইব না। আমরা শুধু এই কলের সময় পাঠানো {business} কল কোডটি জিজ্ঞাসা করব। আপনি যেকোনো সময় কল কেটে আমাদের SMS-এর নম্বরে আবার ফোন করতে পারেন, অথবা কোনো মানুষের সঙ্গে কথা বলতে চাইতে পারেন। | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | এই কলটি রেকর্ড করা হচ্ছে। উদ্দেশ্য: {business}-এর জন্য আপনার KYC তথ্য নিশ্চিত করা। আমরা রেকর্ডিং {retention} দিন রাখি, তারপর মুছে ফেলি। অভিযোগের জন্য আমাদের অভিযোগ আধিকারিকের সঙ্গে {grievance}-এ যোগাযোগ করুন। আপনি যেকোনো সময় 'বন্ধ করুন' বলে থামাতে পারেন। আপনি 'আস্তে বলুন' বা 'পরে ফোন করুন' ও বলতে পারেন। | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | আপনি কি এই রেকর্ড হওয়া কলটি চালিয়ে যেতে সম্মত? দয়া করে হ্যাঁ বা না বলুন। | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | আমি এইমাত্র আপনার রেজিস্টার্ড মোবাইল নম্বরে {business} থেকে একটি 4 সংখ্যার কল কোড SMS করে পাঠিয়েছি। দয়া করে 4টি সংখ্যা আমাকে পড়ে শোনান। | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | এই কলে পরিবারের কেউ কি আপনাকে সাহায্য করছেন? দয়া করে হ্যাঁ বা না বলুন। | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | ধন্যবাদ। যিনি সাহায্য করছেন তিনি কলে থাকতে পারেন, কিন্তু উত্তর {name}-কেই দিতে হবে। আমরা {name}-এর রেজিস্টার্ড ফোনে একটি কোডও পাঠাব। | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ঠিক আছে, আমি কলটি বন্ধ করেছি। আর কিছু জিজ্ঞাসা করা হবে না। ধন্যবাদ। নমস্কার। | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Gujarati (gu): safety and consent lines

File: `astra-voice/server/langs/gu.py`. This file also holds the words Astra understands in Gujarati (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | તમારી સુરક્ષા માટે: અમે ક્યારેય બેંક OTP, PIN, પાસવર્ડ કે આખો કાર્ડ નંબર નહીં માંગીએ. અમે ફક્ત આ કૉલ દરમિયાન મોકલેલો {business} કૉલ કોડ જ પૂછીશું. તમે ક્યારેય પણ કૉલ કાપીને અમારા SMS માંના નંબર પર પાછો કૉલ કરી શકો છો, અથવા કોઈ વ્યક્તિ સાથે વાત કરવાનું કહી શકો છો. | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | આ કૉલ રેકોર્ડ થઈ રહ્યો છે. હેતુ: {business} માટે તમારી KYC વિગતોની પુષ્ટિ કરવી. અમે રેકોર્ડિંગ {retention} દિવસ રાખીએ છીએ અને પછી કાઢી નાખીએ છીએ. ફરિયાદ માટે અમારા ફરિયાદ અધિકારીનો {grievance} પર સંપર્ક કરો. તમે ક્યારેય પણ 'બંધ કરો' કહીને રોકી શકો છો. તમે 'ધીમે બોલો' અથવા 'પછી કૉલ કરો' પણ કહી શકો છો. | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | શું તમે આ રેકોર્ડ થતો કૉલ ચાલુ રાખવા સંમત છો? કૃપા કરીને હા કે ના કહો. | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | મેં હમણાં જ તમારા નોંધાયેલા મોબાઇલ નંબર પર {business} તરફથી 4 અંકનો કૉલ કોડ SMS થી મોકલ્યો છે. કૃપા કરીને મને એ 4 અંક વાંચી સંભળાવો. | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | શું આ કૉલ પર પરિવારનું કોઈ તમને મદદ કરી રહ્યું છે? કૃપા કરીને હા કે ના કહો. | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | આભાર. મદદ કરનાર વ્યક્તિ કૉલ પર રહી શકે છે, પણ જવાબ {name} એ જ આપવા પડશે. અમે {name} ના નોંધાયેલા ફોન પર એક કોડ પણ મોકલીશું. | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ઠીક છે, મેં કૉલ બંધ કર્યો છે. હવે કંઈ પૂછવામાં નહીં આવે. આભાર. આવજો. | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Malayalam (ml): safety and consent lines

File: `astra-voice/server/langs/ml.py`. This file also holds the words Astra understands in Malayalam (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | നിങ്ങളുടെ സുരക്ഷയ്ക്കായി: ഞങ്ങൾ ഒരിക്കലും ബാങ്ക് OTP, PIN, പാസ്‌വേഡ് അല്ലെങ്കിൽ മുഴുവൻ കാർഡ് നമ്പർ ചോദിക്കില്ല. ഈ കോളിനിടെ ഞങ്ങൾ അയയ്ക്കുന്ന {business} കോൾ കോഡ് മാത്രമേ ചോദിക്കൂ. നിങ്ങൾക്ക് എപ്പോൾ വേണമെങ്കിലും കോൾ കട്ട് ചെയ്ത് ഞങ്ങളുടെ SMS-ലെ നമ്പറിലേക്ക് തിരികെ വിളിക്കാം, അല്ലെങ്കിൽ ഒരു വ്യക്തിയോട് സംസാരിക്കാൻ ആവശ്യപ്പെടാം. | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | ഈ കോൾ റെക്കോർഡ് ചെയ്യുന്നുണ്ട്. ഉദ്ദേശ്യം: {business}-നായി നിങ്ങളുടെ KYC വിവരങ്ങൾ സ്ഥിരീകരിക്കുക. ഞങ്ങൾ റെക്കോർഡിംഗ് {retention} ദിവസം സൂക്ഷിക്കും, പിന്നീട് ഇല്ലാതാക്കും. പരാതികൾക്ക് ഞങ്ങളുടെ പരാതി ഓഫീസറെ {grievance}-ൽ ബന്ധപ്പെടുക. 'നിർത്തൂ' എന്ന് പറഞ്ഞ് നിങ്ങൾക്ക് എപ്പോൾ വേണമെങ്കിലും നിർത്താം. 'പതുക്കെ പറയൂ' അല്ലെങ്കിൽ 'പിന്നെ വിളിക്കൂ' എന്നും പറയാം. | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | റെക്കോർഡ് ചെയ്യുന്ന ഈ കോൾ തുടരാൻ നിങ്ങൾ സമ്മതിക്കുന്നുണ്ടോ? ദയവായി അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ. | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | നിങ്ങളുടെ രജിസ്റ്റർ ചെയ്ത മൊബൈൽ നമ്പറിലേക്ക് {business}-ൽ നിന്ന് 4 അക്ക കോൾ കോഡുള്ള ഒരു SMS ഞാൻ ഇപ്പോൾ അയച്ചു. ദയവായി ആ 4 അക്കങ്ങൾ എനിക്ക് വായിച്ചു തരൂ. | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | ഈ കോളിൽ കുടുംബത്തിലെ ആരെങ്കിലും നിങ്ങളെ സഹായിക്കുന്നുണ്ടോ? ദയവായി അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ. | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | നന്ദി. സഹായിക്കുന്നയാൾക്ക് കോളിൽ തുടരാം, പക്ഷേ ഉത്തരങ്ങൾ {name} തന്നെ നൽകണം. {name}-ന്റെ രജിസ്റ്റർ ചെയ്ത ഫോണിലേക്ക് ഞങ്ങൾ ഒരു കോഡും അയയ്ക്കും. | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ശരി, ഞാൻ കോൾ നിർത്തി. ഇനി ഒന്നും ചോദിക്കില്ല. നന്ദി. നമസ്കാരം. | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Punjabi (pa): safety and consent lines

File: `astra-voice/server/langs/pa.py`. This file also holds the words Astra understands in Punjabi (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | ਤੁਹਾਡੀ ਸੁਰੱਖਿਆ ਲਈ: ਅਸੀਂ ਕਦੇ ਵੀ ਤੁਹਾਡਾ ਬੈਂਕ OTP, PIN, ਪਾਸਵਰਡ ਜਾਂ ਪੂਰਾ ਕਾਰਡ ਨੰਬਰ ਨਹੀਂ ਪੁੱਛਾਂਗੇ। ਅਸੀਂ ਸਿਰਫ਼ ਉਹ {business} ਕਾਲ ਕੋਡ ਪੁੱਛਾਂਗੇ ਜੋ ਅਸੀਂ ਇਸ ਕਾਲ ਦੌਰਾਨ ਭੇਜਾਂਗੇ। ਤੁਸੀਂ ਕਿਸੇ ਵੀ ਵੇਲੇ ਫ਼ੋਨ ਕੱਟ ਕੇ ਸਾਡੇ SMS ਵਾਲੇ ਨੰਬਰ 'ਤੇ ਵਾਪਸ ਕਾਲ ਕਰ ਸਕਦੇ ਹੋ, ਜਾਂ ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਨ ਲਈ ਕਹਿ ਸਕਦੇ ਹੋ। | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | ਇਹ ਕਾਲ ਰਿਕਾਰਡ ਹੋ ਰਹੀ ਹੈ। ਮਕਸਦ: {business} ਲਈ ਤੁਹਾਡੇ KYC ਵੇਰਵਿਆਂ ਦੀ ਪੁਸ਼ਟੀ ਕਰਨਾ। ਅਸੀਂ ਰਿਕਾਰਡਿੰਗ {retention} ਦਿਨ ਰੱਖਾਂਗੇ, ਫਿਰ ਮਿਟਾ ਦੇਵਾਂਗੇ। ਸ਼ਿਕਾਇਤ ਲਈ ਸਾਡੇ ਸ਼ਿਕਾਇਤ ਅਧਿਕਾਰੀ ਨਾਲ {grievance} 'ਤੇ ਸੰਪਰਕ ਕਰੋ। ਤੁਸੀਂ ਕਿਸੇ ਵੀ ਵੇਲੇ 'ਬੰਦ ਕਰੋ' ਕਹਿ ਕੇ ਰੋਕ ਸਕਦੇ ਹੋ। ਤੁਸੀਂ 'ਹੌਲੀ ਬੋਲੋ' ਜਾਂ 'ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੋ' ਵੀ ਕਹਿ ਸਕਦੇ ਹੋ। | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | ਕੀ ਤੁਸੀਂ ਇਸ ਰਿਕਾਰਡ ਹੋ ਰਹੀ ਕਾਲ ਨੂੰ ਜਾਰੀ ਰੱਖਣ ਲਈ ਸਹਿਮਤ ਹੋ? ਕਿਰਪਾ ਕਰਕੇ ਹਾਂ ਜਾਂ ਨਹੀਂ ਕਹੋ। | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | ਮੈਂ ਹੁਣੇ ਤੁਹਾਡੇ ਰਜਿਸਟਰਡ ਮੋਬਾਈਲ ਨੰਬਰ 'ਤੇ {business} ਵੱਲੋਂ 4 ਅੰਕਾਂ ਵਾਲੇ ਕਾਲ ਕੋਡ ਨਾਲ ਇੱਕ SMS ਭੇਜਿਆ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਉਹ 4 ਅੰਕ ਮੈਨੂੰ ਪੜ੍ਹ ਕੇ ਸੁਣਾਓ। | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | ਕੀ ਇਸ ਕਾਲ 'ਤੇ ਪਰਿਵਾਰ ਦਾ ਕੋਈ ਜੀਅ ਤੁਹਾਡੀ ਮਦਦ ਕਰ ਰਿਹਾ ਹੈ? ਕਿਰਪਾ ਕਰਕੇ ਹਾਂ ਜਾਂ ਨਹੀਂ ਕਹੋ। | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | ਧੰਨਵਾਦ। ਮਦਦ ਕਰਨ ਵਾਲੇ ਕਾਲ 'ਤੇ ਰਹਿ ਸਕਦੇ ਹਨ, ਪਰ ਜਵਾਬ {name} ਜੀ ਨੂੰ ਆਪ ਦੇਣੇ ਪੈਣਗੇ। ਅਸੀਂ {name} ਜੀ ਦੇ ਰਜਿਸਟਰਡ ਫ਼ੋਨ 'ਤੇ ਇੱਕ ਕੋਡ ਵੀ ਭੇਜਾਂਗੇ। | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ਠੀਕ ਹੈ, ਮੈਂ ਕਾਲ ਬੰਦ ਕਰ ਦਿੱਤੀ ਹੈ। ਹੁਣ ਮੈਂ ਕੁਝ ਨਹੀਂ ਪੁੱਛਾਂਗੀ। ਧੰਨਵਾਦ। ਸਤ ਸ੍ਰੀ ਅਕਾਲ। | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |

## Odia (or): safety and consent lines

File: `astra-voice/server/langs/odia.py`. This file also holds the words Astra understands in Odia (yes/no, numbers, stop, moods): please check those too.

Reviewer: ____________  Date: ________  Signed off: ☐

| Line | Text | English meaning | OK? | Suggested text |
|---|---|---|---|---|
| `safety_notice` | ଆପଣଙ୍କ ସୁରକ୍ଷା ପାଇଁ: ଆମେ କେବେ ବି ଆପଣଙ୍କ ବ୍ୟାଙ୍କ OTP, PIN, ପାସୱାର୍ଡ କିମ୍ବା ପୂରା କାର୍ଡ ନମ୍ବର ପଚାରିବୁ ନାହିଁ। ଆମେ କେବଳ ଏହି କଲ୍ ସମୟରେ ପଠାଉଥିବା {business} କଲ୍ କୋଡ୍ ପଚାରିବୁ। ଆପଣ ଯେକୌଣସି ସମୟରେ ଫୋନ୍ କାଟି ଆମ SMSରେ ଥିବା ନମ୍ବରକୁ ଫେରି କଲ୍ କରିପାରିବେ, କିମ୍ବା ଜଣେ ବ୍ୟକ୍ତିଙ୍କ ସହ କଥା ହେବାକୁ କହିପାରିବେ। | For your safety: we will never ask for a bank OTP, PIN, password or full card number. The only code we ask for is the {business} call code we send during this call. You can hang up at any time and call us back on the number in our SMS, or ask for a person. | ☐ | |
| `privacy_notice` | ଏହି କଲ୍ ରେକର୍ଡ ହେଉଛି। ଉଦ୍ଦେଶ୍ୟ: {business} ପାଇଁ ଆପଣଙ୍କ KYC ବିବରଣୀ ଯାଞ୍ଚ କରିବା। ଆମେ ରେକର୍ଡିଂ {retention} ଦିନ ରଖିବୁ, ତା'ପରେ ଡିଲିଟ୍ କରିଦେବୁ। ଅଭିଯୋଗ ପାଇଁ ଆମ ଅଭିଯୋଗ ଅଧିକାରୀଙ୍କୁ {grievance}ରେ ଯୋଗାଯୋଗ କରନ୍ତୁ। ଆପଣ ଯେକୌଣସି ସମୟରେ 'ବନ୍ଦ କରନ୍ତୁ' କହି ବନ୍ଦ କରିପାରିବେ। 'ଧୀରେ କୁହନ୍ତୁ' କିମ୍ବା 'ପରେ କଲ୍ କରନ୍ତୁ' ବି କହିପାରିବେ। | This call is recorded. Purpose: to confirm your KYC details for {business}. We keep the recording for {retention} days and then delete it. For complaints, contact our grievance officer at {grievance}. You can stop at any time by saying stop. You can also say slowly, or call me later. | ☐ | |
| `consent_ask` | ଆପଣ ଏହି ରେକର୍ଡ ହେଉଥିବା କଲ୍ ଜାରି ରଖିବାକୁ ରାଜି କି? ଦୟାକରି ହଁ କିମ୍ବା ନା କୁହନ୍ତୁ। | Do you agree to continue this recorded call? Please say yes or no. | ☐ | |
| `otp_ask` | ମୁଁ ଏବେ ଆପଣଙ୍କ ପଞ୍ଜୀକୃତ ମୋବାଇଲ୍ ନମ୍ବରକୁ {business}ରୁ 4 ଅଙ୍କର କଲ୍ କୋଡ୍ ଥିବା ଏକ SMS ପଠାଇଲି। ଦୟାକରି ସେହି 4ଟି ଅଙ୍କ ମୋତେ ପଢ଼ି ଶୁଣାନ୍ତୁ। | I have just sent an SMS from {business} with a 4-digit call code to your registered mobile number. Please read the 4 digits to me. | ☐ | |
| `helper_ask` | ଏହି କଲ୍‌ରେ ପରିବାରର କେହି ଆପଣଙ୍କୁ ସାହାଯ୍ୟ କରୁଛନ୍ତି କି? ଦୟାକରି ହଁ କିମ୍ବା ନା କୁହନ୍ତୁ। | Is anyone helping you on this call, such as a family member? Please say yes or no. | ☐ | |
| `helper_noted` | ଧନ୍ୟବାଦ। ସାହାଯ୍ୟକାରୀ କଲ୍‌ରେ ରହିପାରିବେ, କିନ୍ତୁ ଉତ୍ତର {name} ନିଜେ ଦେବେ। ଆମେ {name}ଙ୍କ ପଞ୍ଜୀକୃତ ଫୋନ୍‌କୁ ଏକ କୋଡ୍ ମଧ୍ୟ ପଠାଇବୁ। | Thank you. The helper may stay on the call, but the answers must come from {name}. We will also send a code to {name}'s registered phone. | ☐ | |
| `stopped` | ଠିକ୍ ଅଛି, ମୁଁ କଲ୍ ବନ୍ଦ କରିଦେଲି। ଆଉ କିଛି ପଚାରିବି ନାହିଁ। ଧନ୍ୟବାଦ। ନମସ୍କାର। | Okay, I have stopped the call. Nothing more will be asked. Thank you. Goodbye. | ☐ | |
