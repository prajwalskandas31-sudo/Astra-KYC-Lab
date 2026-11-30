# Native-speaker language review

**Status: not yet reviewed.** No Hindi, Kannada, Tamil or Telugu line has been checked by a native speaker.
The Tamil and Telugu lines are new and need the most careful check. Do not use a language with real customers until its
safety lines below are signed off.

## How to review

1. One reviewer per language: a native speaker who did not write the lines, ideally someone who has done customer calls in that language.
2. For each line, check: (a) the meaning matches the English exactly (especially *never ask for bank OTP / PIN*, *you can stop any time*, the purpose, retention period and grievance contact); (b) it sounds natural and polite when **spoken** to an older, rural customer; (c) numbers, dates and the business name read correctly.
3. Listen to it too: start a call in that language (Edge has natural voices for all four) and check the spoken version, including the romanised fallback.
4. Write the fix in the *Suggested text* column, then a developer updates `astra-voice/server/prompts.py` and sets `REVIEW[lang]` to `"reviewed by <name>, <date>"`.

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
