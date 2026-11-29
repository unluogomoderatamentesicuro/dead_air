#!/usr/bin/env python3
# the fragments from which infinite messages are made, in every language at hand.
# writes ../lib/babel/<code>.ul (12 kHz mu-law) and index.json
import os, sys, json, re
import numpy as np
sys.argv = [sys.argv[0], sys.argv[1]] if len(sys.argv) > 1 else [sys.argv[0], '/tmp/voci']
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voci.py')).read().split('SCENES = []')[0]
exec(src)
OUTB = os.path.join(HERE, '../lib/babel'); os.makedirs(OUTB, exist_ok=True)
EN = dict(S=['The aunt', 'The captain', 'The cat', 'My brother', 'The lighthouse keeper', 'The minister', 'The child', 'The stranger'],
 P=['is waiting at the station.', 'no longer drinks milk.', 'knows the answer.', 'sleeps under the bridge.', 'has no shadow.', 'arrives tomorrow at three.', 'is not at home.', 'speaks with the sea.', 'remembers everything.'],
 Q=['Hello? Is anyone there?', 'Can you hear me?', 'Where are you?', 'Who is speaking?', 'Is it still night there?'],
 A=['Do not say my name.', 'I am here. Speak softly.', 'They are listening to us.', 'There is only snow here.', 'Do not call again.'],
 X=['Attention. Messages for our friends.', 'I repeat.', 'End of transmission.'])
T = r'''
en-GB|ENGLISH|51.5,0|Daniel,Moira
The aunt;The captain;The cat;My brother;The lighthouse keeper;The minister;The child;The stranger
is waiting at the station.;no longer drinks milk.;knows the answer.;sleeps under the bridge.;has no shadow.;arrives tomorrow at three.;is not at home.;speaks with the sea.;remembers everything.
Hello? Is anyone there?;Can you hear me?;Where are you?;Who is speaking?;Is it still night there?
Do not say my name.;I am here. Speak softly.;They are listening to us.;There is only snow here.;Do not call again.
Attention. Messages for our friends.;I repeat.;End of transmission.
zero;one;two;three;four;five;six;seven;eight;nine
en-US|ENGLISH|38,-97|Samantha,Fred
=
en-AU|ENGLISH|-30,140|Karen,Karen
=
en-IN|ENGLISH|20,78|Rishi,Tara
=
en-ZA|ENGLISH|-29,25|Tessa,Tessa
=
it|ITALIAN|42,12.5|Reed.it,Alice
La zia;Il capitano;Il gatto;Mio fratello;Il guardiano del faro;Il ministro;Il bambino;Lo straniero
aspetta alla stazione.;non beve più latte.;conosce la risposta.;dorme sotto il ponte.;non ha ombra.;arriva domani alle tre.;non è in casa.;parla con il mare.;ricorda tutto.
Pronto? C'è qualcuno?;Mi sentite?;Dove siete?;Chi parla?;Lì è ancora notte?
Non dire il mio nome.;Sono qui. Parla piano.;Ci stanno ascoltando.;Qui c'è solo neve.;Non chiamare più.
Attenzione. Messaggi per i nostri amici.;Ripeto.;Fine della trasmissione.
zero;uno;due;tre;quattro;cinque;sei;sette;otto;nove
fr|FRENCH|47,2|Thomas,Flo.fr
La tante;Le capitaine;Le chat;Mon frère;Le gardien du phare;Le ministre;L'enfant;L'étranger
attend à la gare.;ne boit plus de lait.;connaît la réponse.;dort sous le pont.;n'a pas d'ombre.;arrive demain à trois heures.;n'est pas chez lui.;parle avec la mer.;se souvient de tout.
Allô? Il y a quelqu'un?;Vous m'entendez?;Où êtes-vous?;Qui parle?;Fait-il encore nuit là-bas?
Ne dis pas mon nom.;Je suis là. Parle doucement.;Ils nous écoutent.;Ici il n'y a que de la neige.;N'appelle plus.
Attention. Messages pour nos amis.;Je répète.;Fin de transmission.
zéro;un;deux;trois;quatre;cinq;six;sept;huit;neuf
es|SPANISH|40,-4|Mónica,Reed.es
La tía;El capitán;El gato;Mi hermano;El guardián del faro;El ministro;El niño;El extranjero
espera en la estación.;ya no bebe leche.;conoce la respuesta.;duerme debajo del puente.;no tiene sombra.;llega mañana a las tres.;no está en casa.;habla con el mar.;lo recuerda todo.
¿Hola? ¿Hay alguien ahí?;¿Me oyen?;¿Dónde están?;¿Quién habla?;¿Allí todavía es de noche?
No digas mi nombre.;Estoy aquí. Habla bajo.;Nos están escuchando.;Aquí solo hay nieve.;No llames más.
Atención. Mensajes para nuestros amigos.;Repito.;Fin de la transmisión.
cero;uno;dos;tres;cuatro;cinco;seis;siete;ocho;nueve
es-MX|SPANISH|20,-100|Paulina,Paulina
=es
pt-BR|PORTUGUESE|-15,-48|Luciana,Eddy.pt
A tia;O capitão;O gato;Meu irmão;O faroleiro;O ministro;O menino;O estrangeiro
espera na estação.;não bebe mais leite.;conhece a resposta.;dorme debaixo da ponte.;não tem sombra.;chega amanhã às três.;não está em casa.;fala com o mar.;lembra de tudo.
Alô? Tem alguém aí?;Vocês me ouvem?;Onde vocês estão?;Quem fala?;Aí ainda é noite?
Não diga o meu nome.;Estou aqui. Fale baixo.;Estão nos ouvindo.;Aqui só há neve.;Não ligue mais.
Atenção. Mensagens para os nossos amigos.;Repito.;Fim da transmissão.
zero;um;dois;três;quatro;cinco;seis;sete;oito;nove
pt-PT|PORTUGUESE|39,-8|Joana,Joana
=pt-BR
ca|CATALAN|41.5,2|Montse,Montse
La tieta;El capità;El gat;El meu germà;El farer;El ministre;El nen;L'estranger
espera a l'estació.;ja no beu llet.;coneix la resposta.;dorm sota el pont.;no té ombra.;arriba demà a les tres.;no és a casa.;parla amb el mar.;ho recorda tot.
Hola? Hi ha algú?;Em sentiu?;On sou?;Qui parla?;Encara és de nit, aquí?
No diguis el meu nom.;Soc aquí. Parla fluix.;Ens estan escoltant.;Aquí només hi ha neu.;No truquis més.
Atenció. Missatges per als nostres amics.;Repeteixo.;Fi de la transmissió.
zero;u;dos;tres;quatre;cinc;sis;set;vuit;nou
de|GERMAN|51,10|Anna,Reed.de
Die Tante;Der Kapitän;Die Katze;Mein Bruder;Der Leuchtturmwärter;Der Minister;Das Kind;Der Fremde
wartet am Bahnhof.;trinkt keine Milch mehr.;kennt die Antwort.;schläft unter der Brücke.;hat keinen Schatten.;kommt morgen um drei.;ist nicht zu Hause.;spricht mit dem Meer.;erinnert sich an alles.
Hallo? Ist da jemand?;Hört ihr mich?;Wo seid ihr?;Wer spricht?;Ist es bei euch noch Nacht?
Sag meinen Namen nicht.;Ich bin hier. Sprich leise.;Sie hören uns zu.;Hier ist nur Schnee.;Ruf nicht mehr an.
Achtung. Mitteilungen für unsere Freunde.;Ich wiederhole.;Ende der Sendung.
null;eins;zwo;drei;vier;fünf;sechs;sieben;acht;neun
nl|DUTCH|52,5|Xander,Ellen
De tante;De kapitein;De kat;Mijn broer;De vuurtorenwachter;De minister;Het kind;De vreemdeling
wacht op het station.;drinkt geen melk meer.;weet het antwoord.;slaapt onder de brug.;heeft geen schaduw.;komt morgen om drie uur.;is niet thuis.;praat met de zee.;herinnert zich alles.
Hallo? Is daar iemand?;Horen jullie mij?;Waar zijn jullie?;Wie spreekt daar?;Is het daar nog nacht?
Zeg mijn naam niet.;Ik ben hier. Spreek zachtjes.;Ze luisteren mee.;Hier is alleen sneeuw.;Bel niet meer.
Attentie. Berichten voor onze vrienden.;Ik herhaal.;Einde uitzending.
nul;een;twee;drie;vier;vijf;zes;zeven;acht;negen
sv|SWEDISH|60,16|Alva,Alva
Tanten;Kaptenen;Katten;Min bror;Fyrvaktaren;Ministern;Barnet;Främlingen
väntar på stationen.;dricker inte mjölk längre.;vet svaret.;sover under bron.;har ingen skugga.;kommer i morgon klockan tre.;är inte hemma.;talar med havet.;minns allt.
Hallå? Är det någon där?;Hör ni mig?;Var är ni?;Vem talar?;Är det fortfarande natt där?
Säg inte mitt namn.;Jag är här. Tala tyst.;De lyssnar på oss.;Här finns bara snö.;Ring inte mer.
Observera. Meddelanden till våra vänner.;Jag upprepar.;Slut på sändningen.
noll;ett;två;tre;fyra;fem;sex;sju;åtta;nio
nb|NORWEGIAN|62,9|Nora,Nora
Tanten;Kapteinen;Katten;Broren min;Fyrvokteren;Ministeren;Barnet;Den fremmede
venter på stasjonen.;drikker ikke melk lenger.;vet svaret.;sover under broen.;har ingen skygge.;kommer i morgen klokken tre.;er ikke hjemme.;snakker med havet.;husker alt.
Hallo? Er det noen der?;Hører dere meg?;Hvor er dere?;Hvem snakker?;Er det fortsatt natt der?
Ikke si navnet mitt.;Jeg er her. Snakk lavt.;De lytter på oss.;Her er det bare snø.;Ikke ring mer.
Viktig. Meldinger til våre venner.;Jeg gjentar.;Slutt på sendingen.
null;en;to;tre;fire;fem;seks;sju;åtte;ni
da|DANISH|56,10|Sara,Sara
Tanten;Kaptajnen;Katten;Min bror;Fyrpasseren;Ministeren;Barnet;Den fremmede
venter på stationen.;drikker ikke mælk længere.;kender svaret.;sover under broen.;har ingen skygge.;kommer i morgen klokken tre.;er ikke hjemme.;taler med havet.;husker alt.
Hallo? Er der nogen?;Kan I høre mig?;Hvor er I?;Hvem taler?;Er det stadig nat dér?
Sig ikke mit navn.;Jeg er her. Tal sagte.;De lytter til os.;Her er kun sne.;Ring ikke mere.
Bemærk. Meddelelser til vore venner.;Jeg gentager.;Slut på udsendelsen.
nul;en;to;tre;fire;fem;seks;syv;otte;ni
fi|FINNISH|62,25|Satu,Satu
Täti;Kapteeni;Kissa;Veljeni;Majakanvartija;Ministeri;Lapsi;Muukalainen
odottaa asemalla.;ei juo enää maitoa.;tietää vastauksen.;nukkuu sillan alla.;on ilman varjoa.;saapuu huomenna kolmelta.;ei ole kotona.;puhuu meren kanssa.;muistaa kaiken.
Haloo? Onko siellä ketään?;Kuuletteko minua?;Missä te olette?;Kuka puhuu?;Onko siellä vielä yö?
Älä sano nimeäni.;Olen täällä. Puhu hiljaa.;He kuuntelevat meitä.;Täällä on vain lunta.;Älä soita enää.
Huomio. Viestejä ystävillemme.;Toistan.;Lähetys päättyy.
nolla;yksi;kaksi;kolme;neljä;viisi;kuusi;seitsemän;kahdeksan;yhdeksän
ru|RUSSIAN|56,38|Milena,Milena
Тётя;Капитан;Кот;Мой брат;Смотритель маяка;Министр;Ребёнок;Незнакомец
ждёт на вокзале.;больше не пьёт молоко.;знает ответ.;спит под мостом.;не имеет тени.;приезжает завтра в три.;не отвечает дома.;говорит с морем.;помнит всё.
Алло? Есть кто-нибудь?;Вы меня слышите?;Где вы?;Кто говорит?;У вас ещё ночь?
Не называй моё имя.;Я здесь. Говори тише.;Нас слушают.;Здесь только снег.;Больше не звони.
Внимание. Сообщения для наших друзей.;Повторяю.;Конец передачи.
ноль;один;два;три;четыре;пять;шесть;семь;восемь;девять
uk|UKRAINIAN|49,31|Lesya,Lesya
Тітка;Капітан;Кіт;Мій брат;Доглядач маяка;Міністр;Дитина;Незнайомець
чекає на вокзалі.;більше не п'є молока.;знає відповідь.;спить під мостом.;не має тіні.;приїжджає завтра о третій.;не відповідає вдома.;розмовляє з морем.;пам'ятає все.
Алло? Є хто-небудь?;Ви мене чуєте?;Де ви?;Хто говорить?;У вас ще ніч?
Не кажи мого імені.;Я тут. Говори тихо.;Нас слухають.;Тут тільки сніг.;Більше не дзвони.
Увага. Повідомлення для наших друзів.;Повторюю.;Кінець передачі.
нуль;один;два;три;чотири;п'ять;шість;сім;вісім;дев'ять
pl|POLISH|52,20|Zosia,Zosia
Ciotka;Kapitan;Kot;Mój brat;Latarnik;Minister;Dziecko;Nieznajomy
czeka na dworcu.;nie pije już mleka.;zna odpowiedź.;śpi pod mostem.;nie ma cienia.;przyjeżdża jutro o trzeciej.;nie odbiera w domu.;rozmawia z morzem.;pamięta wszystko.
Halo? Czy jest tam ktoś?;Słyszycie mnie?;Gdzie jesteście?;Kto mówi?;Czy tam wciąż jest noc?
Nie mów mojego imienia.;Jestem tutaj. Mów cicho.;Oni nas słuchają.;Tu jest tylko śnieg.;Nie dzwoń więcej.
Uwaga. Wiadomości dla naszych przyjaciół.;Powtarzam.;Koniec nadawania.
zero;jeden;dwa;trzy;cztery;pięć;sześć;siedem;osiem;dziewięć
cs|CZECH|50,15|Zuzana,Zuzana
Teta;Kapitán;Kocour;Můj bratr;Strážce majáku;Ministr;Dítě;Cizinec
čeká na nádraží.;už nepije mléko.;zná odpověď.;spí pod mostem.;nemá stín.;přijede zítra ve tři.;není doma.;mluví s mořem.;pamatuje si všechno.
Haló? Je tam někdo?;Slyšíte mě?;Kde jste?;Kdo mluví?;Je tam ještě noc?
Neříkej mé jméno.;Jsem tady. Mluv tiše.;Poslouchají nás.;Tady je jen sníh.;Už nevolej.
Pozor. Zprávy pro naše přátele.;Opakuji.;Konec vysílání.
nula;jedna;dva;tři;čtyři;pět;šest;sedm;osm;devět
sk|SLOVAK|48.7,19|Laura,Laura
Teta;Kapitán;Kocúr;Môj brat;Strážca majáka;Minister;Dieťa;Cudzinec
čaká na stanici.;už nepije mlieko.;pozná odpoveď.;spí pod mostom.;nemá tieň.;príde zajtra o tretej.;nie je doma.;hovorí s morom.;pamätá si všetko.
Haló? Je tam niekto?;Počujete ma?;Kde ste?;Kto hovorí?;Je tam ešte noc?
Nehovor moje meno.;Som tu. Hovor potichu.;Počúvajú nás.;Tu je len sneh.;Už nevolaj.
Pozor. Správy pre našich priateľov.;Opakujem.;Koniec vysielania.
nula;jeden;dva;tri;štyri;päť;šesť;sedem;osem;deväť
hr|CROATIAN|45,16|Lana,Lana
Teta;Kapetan;Mačka;Moj brat;Čuvar svjetionika;Ministar;Dijete;Stranac
čeka na kolodvoru.;više ne pije mlijeko.;zna odgovor.;spava ispod mosta.;nema sjenu.;dolazi sutra u tri.;nije kod kuće.;razgovara s morem.;pamti sve.
Halo? Ima li koga?;Čujete li me?;Gdje ste?;Tko govori?;Je li tamo još noć?
Ne izgovaraj moje ime.;Ovdje sam. Govori tiho.;Slušaju nas.;Ovdje je samo snijeg.;Ne zovi više.
Pozor. Poruke za naše prijatelje.;Ponavljam.;Kraj prijenosa.
nula;jedan;dva;tri;četiri;pet;šest;sedam;osam;devet
sl|SLOVENE|46,14.5|Tina,Tina
Teta;Kapitan;Mačka;Moj brat;Svetilničar;Minister;Otrok;Tujec
čaka na postaji.;ne pije več mleka.;pozna odgovor.;spi pod mostom.;nima sence.;pride jutri ob treh.;ni doma.;govori z morjem.;se spomni vsega.
Halo? Je kdo tam?;Me slišite?;Kje ste?;Kdo govori?;Je tam še noč?
Ne izgovori mojega imena.;Tukaj sem. Govori tiho.;Poslušajo nas.;Tu je samo sneg.;Ne kliči več.
Pozor. Sporočila za naše prijatelje.;Ponavljam.;Konec oddaje.
nič;ena;dva;tri;štiri;pet;šest;sedem;osem;devet
hu|HUNGARIAN|47,19|Tünde,Tünde
A nagynéni;A kapitány;A macska;A bátyám;A világítótorony őre;A miniszter;A gyerek;Az idegen
az állomáson vár.;már nem iszik tejet.;tudja a választ.;a híd alatt alszik.;nem vet árnyékot.;holnap háromkor érkezik.;nincs otthon.;a tengerrel beszél.;mindenre emlékszik.
Halló? Van ott valaki?;Hallanak engem?;Hol vannak?;Ki beszél?;Ott még éjszaka van?
Ne mondd ki a nevemet.;Itt vagyok. Beszélj halkan.;Lehallgatnak minket.;Itt csak hó van.;Ne hívj többet.
Figyelem. Üzenetek barátainknak.;Ismétlem.;Adás vége.
nulla;egy;kettő;három;négy;öt;hat;hét;nyolc;kilenc
ro|ROMANIAN|45,25|Ioana,Ioana
Mătușa;Căpitanul;Pisica;Fratele meu;Paznicul farului;Ministrul;Copilul;Străinul
așteaptă la gară.;nu mai bea lapte.;știe răspunsul.;doarme sub pod.;nu are umbră.;sosește mâine la trei.;nu este acasă.;vorbește cu marea.;își amintește totul.
Alo? Este cineva acolo?;Mă auziți?;Unde sunteți?;Cine vorbește?;Acolo este încă noapte?
Nu-mi spune numele.;Sunt aici. Vorbește încet.;Ne ascultă.;Aici este numai zăpadă.;Nu mai suna.
Atenție. Mesaje pentru prietenii noștri.;Repet.;Sfârșitul transmisiunii.
zero;unu;doi;trei;patru;cinci;șase;șapte;opt;nouă
bg|BULGARIAN|42.7,25|Daria,Daria
Лелята;Капитанът;Котката;Брат ми;Пазачът на фара;Министърът;Детето;Непознатият
чака на гарата.;вече не пие мляко.;знае отговора.;спи под моста.;няма сянка.;пристига утре в три.;не е вкъщи.;говори с морето.;помни всичко.
Ало? Има ли някой?;Чувате ли ме?;Къде сте?;Кой говори?;Там още ли е нощ?
Не казвай името ми.;Тук съм. Говори тихо.;Слушат ни.;Тук има само сняг.;Не се обаждай повече.
Внимание. Съобщения за нашите приятели.;Повтарям.;Край на предаването.
нула;едно;две;три;четири;пет;шест;седем;осем;девет
el|GREEK|38,23.7|Melina,Melina
Η θεία;Ο καπετάνιος;Η γάτα;Ο αδελφός μου;Ο φαροφύλακας;Ο υπουργός;Το παιδί;Ο ξένος
περιμένει στον σταθμό.;δεν πίνει πια γάλα.;ξέρει την απάντηση.;κοιμάται κάτω από τη γέφυρα.;δεν έχει σκιά.;φτάνει αύριο στις τρεις.;δεν είναι στο σπίτι.;μιλάει με τη θάλασσα.;θυμάται τα πάντα.
Εμπρός; Είναι κανείς εκεί;Με ακούτε;Πού είστε;Ποιος μιλάει;Είναι ακόμα νύχτα εκεί
Μη λες το όνομά μου.;Εδώ είμαι. Μίλα σιγά.;Μας ακούνε.;Εδώ υπάρχει μόνο χιόνι.;Μην ξανακαλέσεις.
Προσοχή. Μηνύματα για τους φίλους μας.;Επαναλαμβάνω.;Τέλος εκπομπής.
μηδέν;ένα;δύο;τρία;τέσσερα;πέντε;έξι;επτά;οκτώ;εννέα
tr|TURKISH|39,35|Yelda,Yelda
Teyze;Kaptan;Kedi;Kardeşim;Fener bekçisi;Bakan;Çocuk;Yabancı
istasyonda bekliyor.;artık süt içmiyor.;cevabı biliyor.;köprünün altında uyuyor.;gölgesiz yürüyor.;yarın üçte geliyor.;evde değil.;denizle konuşuyor.;her şeyi hatırlıyor.
Alo? Kimse var mı?;Beni duyuyor musunuz?;Neredesiniz?;Kim konuşuyor?;Orada hâlâ gece mi?
Adımı söyleme.;Buradayım. Alçak sesle konuş.;Bizi dinliyorlar.;Burada sadece kar var.;Bir daha arama.
Dikkat. Dostlarımıza mesajlar.;Tekrar ediyorum.;Yayın sonu.
sıfır;bir;iki;üç;dört;beş;altı;yedi;sekiz;dokuz
ar|ARABIC|24,45|Majed,Majed
العم;القبطان;القط;أخي;حارس المنارة;الوزير;الطفل;الغريب
ينتظر في المحطة.;لم يعد يشرب الحليب.;يعرف الجواب.;ينام تحت الجسر.;ليس له ظل.;يصل غدا في الثالثة.;ليس في البيت.;يتكلم مع البحر.;يتذكر كل شيء.
ألو؟ هل من أحد هناك؟;هل تسمعونني؟;أين أنتم؟;من يتكلم؟;هل ما زال الليل عندكم؟
لا تقل اسمي.;أنا هنا. تكلم بهدوء.;إنهم يستمعون إلينا.;لا يوجد هنا سوى الثلج.;لا تتصل مرة أخرى.
انتباه. رسائل إلى أصدقائنا.;أكرر.;انتهى الإرسال.
صفر;واحد;اثنان;ثلاثة;أربعة;خمسة;ستة;سبعة;ثمانية;تسعة
he|HEBREW|32,35|Carmit,Carmit
הדוד;הקפטן;החתול;אחי;שומר המגדלור;השר;הילד;הזר
מחכה בתחנה.;כבר לא שותה חלב.;יודע את התשובה.;ישן מתחת לגשר.;בלי צל.;מגיע מחר בשלוש.;לא בבית.;מדבר עם הים.;זוכר הכול.
הלו? יש שם מישהו?;שומעים אותי?;איפה אתם?;מי מדבר?;שם עדיין לילה?
אל תגיד את שמי.;אני כאן. דבר בשקט.;מאזינים לנו.;כאן יש רק שלג.;אל תתקשר יותר.
שימו לב. הודעות לחברינו.;אני חוזר.;סוף השידור.
אפס;אחת;שתיים;שלוש;ארבע;חמש;שש;שבע;שמונה;תשע
hi|HINDI|27,78|Lekha,Lekha
मौसी;कप्तान;बिल्ली;मेरा भाई;प्रकाशस्तंभ का पहरेदार;मंत्री;बच्चा;अजनबी
को स्टेशन पर इंतज़ार है।;को अब दूध नहीं चाहिए।;को जवाब मालूम है।;को पुल के नीचे नींद आती है।;की कोई परछाईं नहीं।;को कल तीन बजे आना है।;का घर खाली है।;को समुद्र से बात करनी है।;को सब याद है।
हैलो? कोई है?;क्या आप मुझे सुन सकते हैं?;आप कहाँ हैं?;कौन बोल रहा है?;क्या वहाँ अभी भी रात है?
मेरा नाम मत लो।;मैं यहाँ हूँ। धीरे बोलो।;वे हमें सुन रहे हैं।;यहाँ सिर्फ़ बर्फ़ है।;फिर मत बुलाना।
ध्यान दें। हमारे मित्रों के लिए संदेश।;मैं दोहराती हूँ।;प्रसारण समाप्त।
शून्य;एक;दो;तीन;चार;पाँच;छह;सात;आठ;नौ
bn|BENGALI|23.8,90|Piya,Piya
মাসি;ক্যাপ্টেন;বিড়াল;আমার ভাই;বাতিঘরের প্রহরী;মন্ত্রী;শিশুটি;আগন্তুক
স্টেশনে অপেক্ষা করছে।;আর দুধ খায় না।;উত্তর জানে।;সেতুর নিচে ঘুমায়।;ছায়াহীন।;কাল তিনটায় আসছে।;বাড়িতে নেই।;সমুদ্রের সাথে কথা বলে।;সব মনে রাখে।
হ্যালো? কেউ আছেন?;আমাকে শুনতে পাচ্ছেন?;আপনারা কোথায়?;কে বলছেন?;ওখানে কি এখনও রাত?
আমার নাম বলো না।;আমি এখানে। আস্তে বলো।;ওরা আমাদের শুনছে।;এখানে শুধু বরফ।;আর ডেকো না।
মনোযোগ দিন। আমাদের বন্ধুদের জন্য বার্তা।;আবার বলছি।;সম্প্রচার শেষ।
শূন্য;এক;দুই;তিন;চার;পাঁচ;ছয়;সাত;আট;নয়
ta|TAMIL|11,78|Vani,Vani
அத்தை;கேப்டன்;பூனை;என் தம்பி;கலங்கரை விளக்கக் காவலர்;அமைச்சர்;குழந்தை;அந்நியர்
நிலையத்தில் காத்திருப்பு.;இனி பால் இல்லை.;பதில் தெரியும்.;பாலத்தின் கீழ் தூக்கம்.;நிழல் இல்லை.;நாளை மூன்று மணிக்கு வருகை.;வீட்டில் இல்லை.;கடலுடன் பேச்சு.;எல்லாம் நினைவில்.
ஹலோ? யாராவது இருக்கிறீர்களா?;நான் பேசுவது கேட்கிறதா?;நீங்கள் எங்கே?;யார் பேசுவது?;அங்கே இன்னும் இரவா?
என் பெயரைச் சொல்லாதே.;நான் இங்கே இருக்கிறேன். மெதுவாகப் பேசு.;அவர்கள் கேட்கிறார்கள்.;இங்கே பனி மட்டுமே.;மீண்டும் அழைக்காதே.
கவனம். நம் நண்பர்களுக்கான செய்திகள்.;மீண்டும் சொல்கிறேன்.;ஒலிபரப்பு முடிந்தது.
பூஜ்யம்;ஒன்று;இரண்டு;மூன்று;நான்கு;ஐந்து;ஆறு;ஏழு;எட்டு;ஒன்பது
th|THAI|14,100.5|Kanya,Kanya
คุณป้า;กัปตัน;แมว;พี่ชายของฉัน;คนเฝ้าประภาคาร;รัฐมนตรี;เด็ก;คนแปลกหน้า
รออยู่ที่สถานี;ไม่ดื่มนมอีกแล้ว;รู้คำตอบ;นอนใต้สะพาน;ไม่มีเงา;จะมาพรุ่งนี้ตอนบ่ายสาม;ไม่อยู่บ้าน;พูดกับทะเล;จำได้ทุกอย่าง
ฮัลโหล มีใครอยู่ไหม;ได้ยินฉันไหม;คุณอยู่ที่ไหน;ใครพูด;ที่นั่นยังเป็นกลางคืนอยู่ไหม
อย่าพูดชื่อฉัน;ฉันอยู่ที่นี่ พูดเบาๆ;พวกเขากำลังฟังเรา;ที่นี่มีแต่หิมะ;อย่าโทรมาอีก
โปรดทราบ ข้อความถึงเพื่อนของเรา;ขอย้ำ;จบการออกอากาศ
ศูนย์;หนึ่ง;สอง;สาม;สี่;ห้า;หก;เจ็ด;แปด;เก้า
vi|VIETNAMESE|16,107|Linh,Linh
Người dì;Thuyền trưởng;Con mèo;Anh trai tôi;Người gác hải đăng;Bộ trưởng;Đứa trẻ;Người lạ
đang đợi ở nhà ga.;không uống sữa nữa.;biết câu trả lời.;ngủ dưới gầm cầu.;không có bóng.;ngày mai ba giờ sẽ đến.;không có ở nhà.;nói chuyện với biển.;nhớ tất cả.
A lô? Có ai ở đó không?;Có nghe tôi không?;Các bạn ở đâu?;Ai đang nói?;Ở đó vẫn còn là đêm sao?
Đừng nói tên tôi.;Tôi ở đây. Nói khẽ thôi.;Họ đang nghe chúng ta.;Ở đây chỉ có tuyết.;Đừng gọi nữa.
Chú ý. Tin nhắn cho các bạn của chúng ta.;Tôi nhắc lại.;Kết thúc buổi phát thanh.
không;một;hai;ba;bốn;năm;sáu;bảy;tám;chín
id|INDONESIAN|-6,107|Damayanti,Damayanti
Bibi;Kapten;Kucing itu;Kakak saya;Penjaga mercusuar;Menteri;Anak itu;Orang asing itu
menunggu di stasiun.;tidak lagi minum susu.;tahu jawabannya.;tidur di bawah jembatan.;tidak punya bayangan.;datang besok jam tiga.;tidak ada di rumah.;berbicara dengan laut.;ingat semuanya.
Halo? Ada orang di sana?;Apakah Anda mendengar saya?;Di mana Anda?;Siapa yang bicara?;Apakah di sana masih malam?
Jangan sebut nama saya.;Saya di sini. Bicaralah pelan.;Mereka mendengarkan kita.;Di sini hanya ada salju.;Jangan telepon lagi.
Perhatian. Pesan untuk teman-teman kita.;Saya ulangi.;Siaran selesai.
nol;satu;dua;tiga;empat;lima;enam;tujuh;delapan;sembilan
ms|MALAY|3,102|Amira,Amira
Mak cik;Kapten;Kucing itu;Abang saya;Penjaga rumah api;Menteri;Budak itu;Orang asing itu
menunggu di stesen.;tidak lagi minum susu.;tahu jawapannya.;tidur di bawah jambatan.;tiada bayang.;tiba esok pukul tiga.;tiada di rumah.;bercakap dengan laut.;ingat segalanya.
Helo? Ada sesiapa di sana?;Boleh dengar saya?;Di mana anda?;Siapa bercakap?;Di sana masih malam?
Jangan sebut nama saya.;Saya di sini. Cakap perlahan.;Mereka mendengar kita.;Di sini hanya ada salji.;Jangan telefon lagi.
Perhatian. Pesanan untuk kawan-kawan kita.;Saya ulangi.;Siaran tamat.
kosong;satu;dua;tiga;empat;lima;enam;tujuh;lapan;sembilan
zh|MANDARIN|35,105|Tingting,Reed.zh
姨妈;船长;那只猫;我哥哥;灯塔看守人;部长;那个孩子;陌生人
在车站等候。;不再喝牛奶了。;知道答案。;睡在桥下。;没有影子。;明天三点到。;不在家。;和大海说话。;什么都记得。
喂？有人吗？;你们听得见我吗？;你们在哪里？;谁在说话？;那边还是夜里吗？
不要说我的名字。;我在这里。小声说。;他们在听我们。;这里只有雪。;不要再呼叫了。
注意。给朋友们的消息。;我重复。;广播结束。
零;一;二;三;四;五;六;七;八;九
zh-TW|MANDARIN|24,121|Meijia,Meijia
阿姨;船長;那隻貓;我哥哥;燈塔看守人;部長;那個孩子;陌生人
在車站等候。;不再喝牛奶了。;知道答案。;睡在橋下。;沒有影子。;明天三點到。;不在家。;和大海說話。;什麼都記得。
喂？有人嗎？;你們聽得見我嗎？;你們在哪裡？;誰在說話？;那邊還是夜裡嗎？
不要說我的名字。;我在這裡。小聲說。;他們在聽我們。;這裡只有雪。;不要再呼叫了。
注意。給朋友們的消息。;我重複。;廣播結束。
零;一;二;三;四;五;六;七;八;九
yue|CANTONESE|22.3,114|Sinji,Sinji
姨媽;船長;隻貓;我大佬;燈塔看守人;部長;個細路;陌生人
喺車站等緊。;唔再飲牛奶。;知道答案。;瞓喺橋底。;冇影。;聽日三點到。;唔喺屋企。;同大海傾偈。;乜都記得。
喂？有冇人呀？;聽唔聽到我呀？;你哋喺邊度？;邊個講嘢？;嗰邊仲係夜晚？
唔好講我個名。;我喺度。細聲啲。;佢哋聽緊我哋。;呢度淨係得雪。;唔好再打嚟。
注意。俾朋友嘅訊息。;我重複。;廣播完畢。
零;一;二;三;四;五;六;七;八;九
ja|JAPANESE|35.7,139.7|Kyoko,Reed.ja
おばさんは;船長は;猫は;兄は;灯台守は;大臣は;子供は;見知らぬ人は
駅で待っています。;もう牛乳を飲みません。;答えを知っています。;橋の下で眠っています。;影がありません。;明日三時に着きます。;家にいません。;海と話しています。;すべて覚えています。
もしもし。誰かいますか。;聞こえますか。;どこにいますか。;誰が話していますか。;そちらはまだ夜ですか。
私の名前を言わないで。;ここにいます。静かに話して。;彼らが聞いています。;ここには雪しかありません。;もう呼ばないで。
お知らせします。友人たちへの伝言です。;繰り返します。;放送を終わります。
ぜろ;いち;に;さん;よん;ご;ろく;なな;はち;きゅう
ko|KOREAN|37.5,127|Yuna,Reed.ko
이모는;선장은;고양이는;우리 형은;등대지기는;장관은;아이는;낯선 사람은
역에서 기다립니다.;더 이상 우유를 마시지 않습니다.;답을 알고 있습니다.;다리 밑에서 잡니다.;그림자가 없습니다.;내일 세 시에 도착합니다.;집에 없습니다.;바다와 이야기합니다.;모든 것을 기억합니다.
여보세요? 누구 있어요?;제 말이 들립니까?;어디에 있습니까?;누가 말하고 있습니까?;거기는 아직 밤입니까?
내 이름을 말하지 마세요.;여기 있어요. 작게 말하세요.;그들이 듣고 있어요.;여기는 눈뿐입니다.;다시는 부르지 마세요.
알립니다. 친구들에게 보내는 전언입니다.;반복합니다.;방송을 마칩니다.
공;하나;둘;삼;사;오;육;칠;팔;구
sw|SWAHILI|-2,37|Grandma.it,Reed.it
Shangazi;Nahodha;Paka;Ndugu yangu;Mlinzi wa mnara;Waziri;Mtoto;Mgeni
anasubiri kituoni.;hanywi tena maziwa.;anajua jibu.;analala chini ya daraja.;hana kivuli.;anafika kesho saa tisa.;hayupo nyumbani.;anazungumza na bahari.;anakumbuka yote.
Halo? Kuna mtu hapo?;Mnanisikia?;Mko wapi?;Nani anasema?;Huko bado ni usiku?
Usiseme jina langu.;Niko hapa. Sema polepole.;Wanatusikiliza.;Hapa kuna theluji tu.;Usipige tena.
Tahadhari. Ujumbe kwa marafiki zetu.;Narudia.;Mwisho wa matangazo.
sifuri;moja;mbili;tatu;nne;tano;sita;saba;nane;tisa
ha|HAUSA|12,8|Reed.es,Reed.es
Goggo;Kyaftin;Kyanwa;Dan uwana;Mai gadi;Minista;Yaro;Bako
yana jira a tasha.;ba ya shan madara.;ya san amsa.;yana barci a karkashin gada.;ba shi da inuwa.;zai zo gobe da karfe uku.;ba ya gida.;yana magana da teku.;yana tuna komai.
Alo? Akwai wani a can?;Kuna jina?;Kuna ina?;Wa yake magana?;Har yanzu dare ne a can?
Kada ka fadi sunana.;Ina nan. Yi magana a hankali.;Suna sauraronmu.;Nan sai kankara kawai.;Kada ka sake kira.
Ku saurara. Sakonni ga abokanmu.;Na maimaita.;Karshen shirin.
sifili;daya;biyu;uku;hudu;biyar;shida;bakwai;takwas;tara
yo|YORUBA|7.4,4|Alice,Alice
Anti mi;Ogagun;Ologbo;Arakunrin mi;Oluso ile ina;Minisita;Omo naa;Alejo
n duro ni ibudo.;ko mu wara mo.;mo idahun.;n sun labe afara.;ko ni ojiji.;n bo ni ola ni ago meta.;ko si nile.;n ba okun soro.;ranti ohun gbogbo.
E nle? Se enikan wa nibe?;Se e n gbo mi?;Nibo ni e wa?;Tani n soro?;Se oru si ni nibe?
Ma daruko mi.;Mo wa nibi. Soro jeje.;Won n gbo wa.;Yinyin nikan lo wa nibi.;Ma pe mi mo.
E feti sile. Ise fun awon ore wa.;Mo tun so.;Opin eto.
odo;okan;eji;eta;erin;arun;efa;eje;ejo;esan
zu|ZULU|-29,31|Grandpa.it,Alice
U-anti;Ukaputeni;Ikati;Umfowethu;Umlindi;Ungqongqoshe;Ingane;Isihambi
ilinde esiteshini.;ayisaluphuzi ubisi.;iyazi impendulo.;ilala ngaphansi kwebhuloho.;ayinaso isithunzi.;ifika kusasa ngo-three.;ayikho ekhaya.;ikhuluma nolwandle.;ikhumbula konke.
Sawubona? Ukhona yini?;Niyangizwa?;Nikuphi?;Ubani okhulumayo?;Kusesebusuku lapho?
Ungasho igama lami.;Ngilapha. Khuluma kancane.;Bayasilalela.;Lapha kuneqhwa kuphela.;Ungabe usashaya.
Qaphelani. Imiyalezo yabangane bethu.;Ngiyaphinda.;Isiphetho sohlelo.
iqanda;kunye;kubili;kuthathu;kune;kuhlanu;isithupha;isikhombisa;isishiyagalombili;isishiyagalolunye
'''
def ulaw(x):
    x = np.clip(x, -1, 1); y = np.sign(x) * np.log1p(255 * np.abs(x)) / np.log(256)
    return np.round((y + 1) * 127.5).astype(np.uint8).tobytes()
L_ = [l for l in T.strip().split('\n')]
packs, i = {}, 0
while i < len(L_):
    code, lang, pos, voices = L_[i].split('|'); i += 1
    if L_[i].startswith('='): body = packs[L_[i][1:] or 'en-GB'][3]; i += 1
    else:
        b = L_[i:i + 6]; i += 6
        if code == 'el': b[2] = b[2].replace('Εμπρός; Είναι κανείς εκεί', 'Εμπρός, είναι κανείς εκεί')
        body = [x.split(';') for x in b]
    for k, n in zip(range(6), (8, 9, 5, 5, 3, 10)): assert len(body[k]) == n, (code, k, len(body[k]))
    packs[code] = (lang, [float(q) for q in pos.split(',')], voices.split(','), body)
index, tot = {}, 0
for code, (lang, pos, voices, body) in packs.items():
    blob, idx = b'', []
    for k in range(6):
        row = []
        for n, text in enumerate(body[k]):
            v = voices[0] if k in (0, 1, 2, 4, 5) else voices[1]
            x = norm(say(v, text, 150 if k != 5 else None), .2)
            x = np.tanh(bp(x, 260, 3300) * 2.0) * .42
            f = np.minimum(1, np.arange(len(x)) / 60.); x = x * f * f[::-1]
            u = ulaw(x); row.append([len(blob), len(u)]); blob += u
        idx.append(row)
    open(os.path.join(OUTB, code + '.ul'), 'wb').write(blob); tot += len(blob)
    index[code] = {'lang': lang, 'pos': pos, 'two': voices[0] != voices[1], 'i': idx}
    print(code, len(blob) // 12000, 's', flush=True)
json.dump({'en': [EN[k] for k in 'SPQAX'], 'packs': index}, open(os.path.join(OUTB, 'index.json'), 'w'), separators=(',', ':'))
print('DONE', len(packs), 'languages', round(tot / 1e6, 1), 'MB')
