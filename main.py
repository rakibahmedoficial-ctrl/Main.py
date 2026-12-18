import requests
import time
import json
import os
import uuid
import threading
import random
import traceback
import re
import html
import pyotp
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime 
from dotenv import load_dotenv

load_dotenv()

# ==========================================
# Configuration (Token & Owner ID)
# ==========================================
DEFAULT_BOT_TOKEN = "bot-token"

def _resolve_bot_token():
    """Use the env token when Telegram accepts it, else fall back to the built-in one."""
    env_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    for label, candidate in (("env", env_token), ("built-in", DEFAULT_BOT_TOKEN)):
        if not candidate:
            continue
        try:
            response = requests.get(
                f"https://api.telegram.org/bot{candidate}/getMe", timeout=10)
            if response.ok and response.json().get("ok"):
                if label == "env":
                    print(f"🔑 Bot token: env (…{candidate[-6:]})")
                elif env_token and env_token != DEFAULT_BOT_TOKEN:
                    print(f"⚠️ Env token was rejected by Telegram; using built-in token (…{candidate[-6:]})")
                return candidate
            print(f"⚠️ {label} token rejected: {str(response.text)[:120]}")
        except Exception as exc:
            print(f"⚠️ {label} token check failed: {str(exc)[:120]}")
    return env_token or DEFAULT_BOT_TOKEN

TOKEN = _resolve_bot_token()
if not TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN is required in .env or Replit Secrets")
BASE_URL = f"https://api.telegram.org/bot{TOKEN}"
FILE_URL = f"https://api.telegram.org/file/bot{TOKEN}/"

try:
    OWNER_ID = int(os.environ.get("OWNER_ID", "owner-id").strip())
except (TypeError, ValueError):
    raise RuntimeError("OWNER_ID must be set to a numeric Telegram user ID in .env or Replit Secrets")
BOT_USERNAME = ""
BOT_BUILD = "2026-10-25-r17"
LEGACY_DB_FILE = "bot_data.json"

# ==========================================
# Premium Emoji Database
# ==========================================
PEM = {
    "ok": '<tg-emoji emoji-id="5352694861990501856">✅</tg-emoji>',
    "no": '<tg-emoji emoji-id="6267000941547885720">❌</tg-emoji>',
    "warn": '<tg-emoji emoji-id="5336944168944047463">⚠️</tg-emoji>',
    "admin": '<tg-emoji emoji-id="5353032893096567467">📊</tg-emoji>',
    "user": '<tg-emoji emoji-id="5352861489541714456">👤</tg-emoji>',
    "file": '<tg-emoji emoji-id="5352721946054268944">📁</tg-emoji>',
    "rocket": '<tg-emoji emoji-id="5352597830089347330">🚀</tg-emoji>',
    "graph": '<tg-emoji emoji-id="5352877703043258544">📊</tg-emoji>',
    "money": '<tg-emoji emoji-id="5348469219761626211">💸</tg-emoji>',
    "gift": '<tg-emoji emoji-id="5420396762189831222">🎁</tg-emoji>',
    "msg": '<tg-emoji emoji-id="5337302974806922068">💬</tg-emoji>',
    "gear": '<tg-emoji emoji-id="5420155432272438703">⚙️</tg-emoji>',
    "link": '<tg-emoji emoji-id="5420517437885943844">🔗</tg-emoji>',
    "trash": '<tg-emoji emoji-id="5422557736330106570">🗑</tg-emoji>',
    "upload": '<tg-emoji emoji-id="5353001161878182134">📤</tg-emoji>',
    "world": '<tg-emoji emoji-id="5336972142066047577">🌐</tg-emoji>',
    "lock": '<tg-emoji emoji-id="5353022963132174959">🔐</tg-emoji>',
    "phone": '<tg-emoji emoji-id="4969841369850840381">📱</tg-emoji>',
    "num": '<tg-emoji emoji-id="5352862640592949843">🔢</tg-emoji>',
    "pin": '<tg-emoji emoji-id="5352922460897452503">📍</tg-emoji>',
    "star": '<tg-emoji emoji-id="5352552689983067014">✨</tg-emoji>',
    "hi": '<tg-emoji emoji-id="5353027129250453493">👋</tg-emoji>'
}

GLOBAL_BODY_EMOJIS = {
    "➖": "5870818207383686839", "🚫": "5334807341109908955", "😒": "5334763399299506604",
    "🖥": "5334880948259427772", "🌐": "5334590977837403844", "🌟": "5337102391244263212",
    "🕓": "5336983442125001376", "⌛": "4958503072801228000", "💬": "5337302974806922068",
    "🔐": "5337255927735163754", "🍏": "6217644551771790254", "❔": "5336850036145823599",
    "⚠️": "5336944168944047463", "🔥": "5337267511261960341", "💸": "5348469219761626211",
    "🥚": "5348390922507817684", "👨‍⚖": "5334763399299506604", "🐁": "5348494358205207761",
    "🧻": "5348486915026884464", "⚗": "5346311574221000149", "🛴": "5348075478634766440",
    "📊": "5353032893096567467", "🔢": "5352862640592949843", "👤": "5352861489541714456",
    "📁": "5352721946054268944", "🚀": "5352597830089347330", "💎": "5352838545826420397",
    "📍": "5352922460897452503", "👋": "5353027129250453493", "✅": "5352694861990501856",
    "1️⃣": "5352651766288652742", "2️⃣": "5355186458418257716", "3️⃣": "5352867219028091093",
    "4️⃣": "5352566657216714037", "5️⃣": "5353086880835474989", "6️⃣": "5354859211975071385",
    "7️⃣": "5352859127309707652", "8️⃣": "5352957533600389988", "9️⃣": "5353060913463204207",
    "🔤": "5352727417842606016", "📣": "5352980533150259581", "📤": "5353001161878182134",
    "✨": "5352552689983067014", "🔹": "5352638632278660622", "🎙": "5355102594886833928",
    "💴": "5352985330628730418", "📅": "5352585194295564660", "📴": "5352974971167611327",
    "✏️": "5395444784611480792", "📱": "6217644551771790254", "🔗": "5420517437885943844",
    "❌": "5420130255174145507", "⚙️": "5420155432272438703", "🫂": "5420145051336485498",
    "➕": "5420323438508155202", "🗑": "5422557736330106570", "🎁": "5420396762189831222",
    "➤": "5420618897898381296", "🏢": "5420156334215565595", "💳": "5190899075968441286",
    "📝": "5192739271886282680", "🛡": "5190447043545438788", "🤝": "5192805934073685937",
    "💰": "5190576863226933563", "👀": "5190645917711114179", "🕹": "5193100774988617665",
    "🟢": "5192812028632274956", "🧪": "5190781475468915802", "🎨": "5190751148704833975",
    "📂": "5257969839313526622", "🌍": "5780471598922337683", "📌": "5318986077455795572",
    "📢": "5789428375261023681", "🆔": "5352862640592949843", "📈": "5352877703043258544",
    "🔔": "5352980533150259581", "🏦": "5348469219761626211", "🧾": "5192739271886282680",
    "👨‍⚖️": "5334763399299506604"
}

# ==========================================
# 🚩 Default premium flag emoji pack (build r13)
# ==========================================
# Format: <flag>|<custom_emoji_id>  — these are the *defaults*; the admin can still
# override any single flag from Premium Emoji Management.
_FLAG_EMOJI_PACK_RAW = """
🚩|5294236848103643477
🇦🇫|5291937511591925566
🇦🇽|5294077418917616055
🇦🇱|5294202819077756005
🇩🇿|5294048127240655242
🇦🇸|5291994273879709721
🇦🇩|5294215205763434181
🇦🇴|5294516785482062829
🇦🇮|5292186323342350940
🇦🇬|5294005972136647964
🇦🇷|5292208210495689627
🇦🇲|5291978717508164018
🇦🇼|5294007002928798927
🇦🇺|5294444247779399477
🇦🇹|5291975174160145850
🇦🇿|5294323533428579078
🇧🇸|5294031587321600012
🇧🇭|5294108398516720753
🇧🇩|5291824687096027834
🇧🇧|5294526187165471742
🇧🇾|5294134426018536120
🇧🇪|5291774466043435275
🇧🇿|5294171848068584842
🇧🇯|5293984969746566866
🇧🇹|5294121983498277263
🇧🇴|5294201479047957700
🇧🇼|5294026179957772585
🇧🇷|5291892229751723900
🇧🇳|5292098293692650297
🇧🇬|5294308947719640437
🇧🇫|5294153164960848949
🇧🇮|5294051631933967760
🇰🇭|5294225191562400452
🇨🇲|5291997306126626950
🇨🇦|5292290347450259214
🇨🇻|5292203503211535593
🇨🇫|5294210571493724819
🇹🇩|5291780728105753403
🇨🇱|5294231037012888049
🇨🇳|5294068833277990704
🇨🇴|5294010206974397371
🇰🇲|5294351381996521508
🇨🇬|5294035229453865597
🇨🇰|5292098684534675100
🇨🇷|5292063805105263554
🇨🇮|5293991322003200135
🇭🇷|5291999676948569127
🇨🇺|5291963947115631526
🇨🇾|5294062721539526918
🇨🇿|5294242852467923382
🇩🇰|5294531860817268837
🇩🇯|5294127214768468283
🇩🇲|5294485513825178032
🇩🇴|5294522197140857947
🇪🇨|5292083733753517221
🇪🇬|5293992082212409502
🇸🇻|5294337307388695687
🏴󠁧󠁢󠁥󠁮󠁧󠁿|5294410107084365278
🇬🇶|5292170045416297012
🇪🇷|5291922054004625949
🇪🇪|5291951143818123103
🇪🇹|5292245976143124155
🇪🇺|5291992809295861098
🇬🇮|5292055799286224027
🇬🇲|5294399820637688352
🇬🇱|5292014752283774878
🇫🇮|5294049961191690629
??🇷|5291817660529533837
🇬🇦|5294321325815389139
🇬🇪|5294349389131697267
🇩🇪|5292013274815028523
🇬🇭|5294347396266873249
🇬🇷|5291948395039054764
🇬🇼|5294409819321550432
🇬🇹|5294336633078831209
🇬🇳|5291892096607739008
🇬🇾|5292062692708736193
🇭🇹|5292045130587462814
🇭🇳|5291901034434682297
🇭🇰|5292166459118606932
🇭🇺|5294229581018975260
🇮🇸|5294354358408859664
🇮🇳|5291933173674957761
🇮🇷|5294220170745630736
🇮🇶|5294325010897327367
🇮🇪|5294471971793293647
🇮🇲|5294318478252070646
🇮🇱|5294069056616289553
🇮🇹|5291826830284709120
🇯🇲|5294505107465982830
🇯🇵|5291799063321139445
🇯🇪|5291950280529697493
🇯🇴|5291988613112814801
🇰🇿|5294227175837290463
??🇪|5292111852904416801
🇰🇮|5294538934628405146
🇰🇵|5294193812531333564
🇰🇷|5294408281723262763
🇰🇼|5292066437920218075
🇰🇬|5292091954320922577
🇱🇦|5291981530711746037
🇱🇻|5292236016113966127
🇱🇧|5294193108156699621
🇱🇸|5292040693886247604
🇱🇷|5291793810576137439
🇱🇾|5291858711826946840
🇱🇮|5292048742654957785
🇱🇹|5294343084119708700
🇱🇺|5294423709245787718
🇲🇰|5294023611567332075
🇲🇬|5291991568050312348
🇲🇼|5294241881805312589
🇲🇾|5291858351049696702
🇲🇻|5292004203844097218
🇲🇱|5292086972158858331
🇲🇹|5294532213004588353
🇲🇭|5294180730060954484
🇲🇷|5294429743674840973
🇲🇺|5294127824653797277
🇲🇽|5294535073452809778
🇫🇲|5291838156113470124
🇲🇩|5294158486425325375
🇲🇨|5294378161117614233
🇲🇳|5294316532631883496
🇲🇦|5292108962391414885
🇲🇿|5294086708931874940
🇲🇲|5294254478944393569
🇳🇦|5292021761670404922
🇳🇷|5294463274484521342
🇳🇵|5294458756178924088
🇳🇱|5291917797692042265
🇳🇿|5294189019347833274
🇳🇮|5294240825243358100
🇳🇪|5291809418487290691
🇳🇬|5294456308047563965
🇳🇺|5294471336138134209
🇳🇴|5291761718580502030
🇴🇲|5291813666209946812
🇵🇰|5291825606219029010
🇵🇸|5294289826525238172
🇵🇦|5291959935616178405
🇵🇬|5291917995260533077
🇵🇾|5294525611639852679
🇵🇭|5291798075478661634
🇵🇪|5292099427564018941
🇵🇱|5292190970496963836
🇵🇹|5294436555492973610
🇵🇷|5292121516580820347
🇶🇦|5292166360334357676
🇷🇴|5294107724206856227
🇷🇺|5294335323113807278
🇷🇼|5294191265615729158
🇸🇲|5292147350809106831
🇸🇹|5292183188016222701
🇸🇦|5294163983983463099
🏴󠁧󠁢󠁳󠁣󠁴󠁿|5294434665707368018
🇸🇳|5292087023698466689
🇷🇸|5294458584380230360
🇸🇨|5291891186074672309
🇸🇱|5294494314213167952
🇸🇬|5294451304410663668
🇸🇰|5294538440707166931
🇸🇮|5294279359689938006
🇸🇧|5294283890880433237
🇸🇴|5294058817414255960
🇿🇦|5294325281480266304
🇪🇸|5294513087515216901
🇱🇰|5292102670264328257
🇸🇩|5294177148058228060
🇸🇷|5294396668131692138
🇸🇿|5294312482477724867
🇸🇪|5291737091238026321
🇨🇭|5291791748991835084
🇸🇾|5294013428199869487
🇹🇼|5294095745543069603
🇹🇯|5294120269806328883
🇹🇿|5292146096678658977
🇹🇭|5293994384314882755
🇹🇬|5294097669688415562
🇹🇴|5294283689016973348
🇹🇹|5294362935458548705
🇹🇳|5294484680601521871
🇹🇷|5293993400767367408
🇹🇲|5294098958178603764
🇹🇨|5294320866253884749
🇺🇸|5294244076533600593
🇺🇬|5294192317882716626
🇦🇪|5294314831824835370
🇬🇧|5293993521026453119
🇺🇦|5294263837678131580
🇻🇺|5294448585696368047
🇺🇿|5294217645304864345
🇺🇾|5291928449210932974
🇻🇪|5294476442854247878
🇻🇳|5294235963340379688
🇻🇮|5294228039125718124
🏴󠁧󠁢󠁷󠁬󠁳󠁿|5294139949346476093
🇾🇪|5294058972033076492
🇿🇲|5294100109229838880
🇿🇼|5294422158762592930
"""

FLAG_CUSTOM_EMOJI_IDS = {}
for _flag_pack_line in _FLAG_EMOJI_PACK_RAW.splitlines():
    _flag_pack_line = _flag_pack_line.strip()
    if not _flag_pack_line or "|" not in _flag_pack_line:
        continue
    _flag_char, _flag_emoji_id = _flag_pack_line.rsplit("|", 1)
    if not _flag_emoji_id.strip().isdigit():
        continue
    FLAG_CUSTOM_EMOJI_IDS[_flag_char.strip()] = _flag_emoji_id.strip()
del _flag_pack_line, _flag_char, _flag_emoji_id
# The source pack has one mangled line ("??🇪") whose emoji-id sits between 🇰🇿 and
# 🇰🇮 — that is Kenya's flag, so restore it instead of losing the id.
if "??🇪" in FLAG_CUSTOM_EMOJI_IDS:
    FLAG_CUSTOM_EMOJI_IDS["🇰🇪"] = FLAG_CUSTOM_EMOJI_IDS.pop("??🇪")
DEFAULT_FLAG_CUSTOM_EMOJI_ID = FLAG_CUSTOM_EMOJI_IDS.get("🚩", "5294236848103643477")

# ==========================================
# 🌍 Comprehensive World Country Database
# ==========================================
COUNTRY_DB = {
    "1":   {"iso": "US", "name": "United States"},
    "7":   {"iso": "RU", "name": "Russia"},
    "20":  {"iso": "EG", "name": "Egypt"},
    "27":  {"iso": "ZA", "name": "South Africa"},
    "30":  {"iso": "GR", "name": "Greece"},
    "31":  {"iso": "NL", "name": "Netherlands"},
    "32":  {"iso": "BE", "name": "Belgium"},
    "33":  {"iso": "FR", "name": "France"},
    "34":  {"iso": "ES", "name": "Spain"},
    "36":  {"iso": "HU", "name": "Hungary"},
    "39":  {"iso": "IT", "name": "Italy"},
    "40":  {"iso": "RO", "name": "Romania"},
    "41":  {"iso": "CH", "name": "Switzerland"},
    "43":  {"iso": "AT", "name": "Austria"},
    "44":  {"iso": "GB", "name": "United Kingdom"},
    "45":  {"iso": "DK", "name": "Denmark"},
    "46":  {"iso": "SE", "name": "Sweden"},
    "47":  {"iso": "NO", "name": "Norway"},
    "48":  {"iso": "PL", "name": "Poland"},
    "49":  {"iso": "DE", "name": "Germany"},
    "51":  {"iso": "PE", "name": "Peru"},
    "52":  {"iso": "MX", "name": "Mexico"},
    "53":  {"iso": "CU", "name": "Cuba"},
    "54":  {"iso": "AR", "name": "Argentina"},
    "55":  {"iso": "BR", "name": "Brazil"},
    "56":  {"iso": "CL", "name": "Chile"},
    "57":  {"iso": "CO", "name": "Colombia"},
    "58":  {"iso": "VE", "name": "Venezuela"},
    "60":  {"iso": "MY", "name": "Malaysia"},
    "61":  {"iso": "AU", "name": "Australia"},
    "62":  {"iso": "ID", "name": "Indonesia"},
    "63":  {"iso": "PH", "name": "Philippines"},
    "64":  {"iso": "NZ", "name": "New Zealand"},
    "65":  {"iso": "SG", "name": "Singapore"},
    "66":  {"iso": "TH", "name": "Thailand"},
    "81":  {"iso": "JP", "name": "Japan"},
    "82":  {"iso": "KR", "name": "South Korea"},
    "84":  {"iso": "VN", "name": "Vietnam"},
    "86":  {"iso": "CN", "name": "China"},
    "90":  {"iso": "TR", "name": "Turkey"},
    "91":  {"iso": "IN", "name": "India"},
    "92":  {"iso": "PK", "name": "Pakistan"},
    "93":  {"iso": "AF", "name": "Afghanistan"},
    "94":  {"iso": "LK", "name": "Sri Lanka"},
    "95":  {"iso": "MM", "name": "Myanmar"},
    "98":  {"iso": "IR", "name": "Iran"},
    "212": {"iso": "MA", "name": "Morocco"},
    "213": {"iso": "DZ", "name": "Algeria"},
    "216": {"iso": "TN", "name": "Tunisia"},
    "218": {"iso": "LY", "name": "Libya"},
    "220": {"iso": "GM", "name": "Gambia"},
    "221": {"iso": "SN", "name": "Senegal"},
    "222": {"iso": "MR", "name": "Mauritania"},
    "223": {"iso": "ML", "name": "Mali"},
    "224": {"iso": "GN", "name": "Guinea"},
    "225": {"iso": "CI", "name": "Ivory Coast"},
    "226": {"iso": "BF", "name": "Burkina Faso"},
    "227": {"iso": "NE", "name": "Niger"},
    "228": {"iso": "TG", "name": "Togo"},
    "229": {"iso": "BJ", "name": "Benin"},
    "230": {"iso": "MU", "name": "Mauritius"},
    "231": {"iso": "LR", "name": "Liberia"},
    "232": {"iso": "SL", "name": "Sierra Leone"},
    "233": {"iso": "GH", "name": "Ghana"},
    "234": {"iso": "NG", "name": "Nigeria"},
    "235": {"iso": "TD", "name": "Chad"},
    "236": {"iso": "CF", "name": "Central African Republic"},
    "237": {"iso": "CM", "name": "Cameroon"},
    "238": {"iso": "CV", "name": "Cape Verde"},
    "239": {"iso": "ST", "name": "Sao Tome and Principe"},
    "240": {"iso": "GQ", "name": "Equatorial Guinea"},
    "241": {"iso": "GA", "name": "Gabon"},
    "242": {"iso": "CG", "name": "Congo"},
    "243": {"iso": "CD", "name": "DR Congo"},
    "244": {"iso": "AO", "name": "Angola"},
    "245": {"iso": "GW", "name": "Guinea-Bissau"},
    "248": {"iso": "SC", "name": "Seychelles"},
    "249": {"iso": "SD", "name": "Sudan"},
    "250": {"iso": "RW", "name": "Rwanda"},
    "251": {"iso": "ET", "name": "Ethiopia"},
    "252": {"iso": "SO", "name": "Somalia"},
    "253": {"iso": "DJ", "name": "Djibouti"},
    "254": {"iso": "KE", "name": "Kenya"},
    "255": {"iso": "TZ", "name": "Tanzania"},
    "256": {"iso": "UG", "name": "Uganda"},
    "257": {"iso": "BI", "name": "Burundi"},
    "258": {"iso": "MZ", "name": "Mozambique"},
    "260": {"iso": "ZM", "name": "Zambia"},
    "261": {"iso": "MG", "name": "Madagascar"},
    "263": {"iso": "ZW", "name": "Zimbabwe"},
    "264": {"iso": "NA", "name": "Namibia"},
    "265": {"iso": "MW", "name": "Malawi"},
    "266": {"iso": "LS", "name": "Lesotho"},
    "267": {"iso": "BW", "name": "Botswana"},
    "268": {"iso": "SZ", "name": "Eswatini"},
    "269": {"iso": "KM", "name": "Comoros"},
    "290": {"iso": "SH", "name": "Saint Helena"},
    "291": {"iso": "ER", "name": "Eritrea"},
    "297": {"iso": "AW", "name": "Aruba"},
    "298": {"iso": "FO", "name": "Faroe Islands"},
    "299": {"iso": "GL", "name": "Greenland"},
    "350": {"iso": "GI", "name": "Gibraltar"},
    "351": {"iso": "PT", "name": "Portugal"},
    "352": {"iso": "LU", "name": "Luxembourg"},
    "353": {"iso": "IE", "name": "Ireland"},
    "354": {"iso": "IS", "name": "Iceland"},
    "355": {"iso": "AL", "name": "Albania"},
    "356": {"iso": "MT", "name": "Malta"},
    "357": {"iso": "CY", "name": "Cyprus"},
    "358": {"iso": "FI", "name": "Finland"},
    "359": {"iso": "BG", "name": "Bulgaria"},
    "370": {"iso": "LT", "name": "Lithuania"},
    "371": {"iso": "LV", "name": "Latvia"},
    "372": {"iso": "EE", "name": "Estonia"},
    "373": {"iso": "MD", "name": "Moldova"},
    "374": {"iso": "AM", "name": "Armenia"},
    "375": {"iso": "BY", "name": "Belarus"},
    "376": {"iso": "AD", "name": "Andorra"},
    "377": {"iso": "MC", "name": "Monaco"},
    "378": {"iso": "SM", "name": "San Marino"},
    "380": {"iso": "UA", "name": "Ukraine"},
    "381": {"iso": "RS", "name": "Serbia"},
    "382": {"iso": "ME", "name": "Montenegro"},
    "385": {"iso": "HR", "name": "Croatia"},
    "386": {"iso": "SI", "name": "Slovenia"},
    "387": {"iso": "BA", "name": "Bosnia and Herzegovina"},
    "389": {"iso": "MK", "name": "North Macedonia"},
    "420": {"iso": "CZ", "name": "Czech Republic"},
    "421": {"iso": "SK", "name": "Slovakia"},
    "423": {"iso": "LI", "name": "Liechtenstein"},
    "500": {"iso": "FK", "name": "Falkland Islands"},
    "501": {"iso": "BZ", "name": "Belize"},
    "502": {"iso": "GT", "name": "Guatemala"},
    "503": {"iso": "SV", "name": "El Salvador"},
    "504": {"iso": "HN", "name": "Honduras"},
    "505": {"iso": "NI", "name": "Nicaragua"},
    "506": {"iso": "CR", "name": "Costa Rica"},
    "507": {"iso": "PA", "name": "Panama"},
    "509": {"iso": "HT", "name": "Haiti"},
    "591": {"iso": "BO", "name": "Bolivia"},
    "592": {"iso": "GY", "name": "Guyana"},
    "593": {"iso": "EC", "name": "Ecuador"},
    "595": {"iso": "PY", "name": "Paraguay"},
    "597": {"iso": "SR", "name": "Suriname"},
    "598": {"iso": "UY", "name": "Uruguay"},
    "670": {"iso": "TL", "name": "East Timor"},
    "673": {"iso": "BN", "name": "Brunei"},
    "675": {"iso": "PG", "name": "Papua New Guinea"},
    "676": {"iso": "TO", "name": "Tonga"},
    "677": {"iso": "SB", "name": "Solomon Islands"},
    "678": {"iso": "VU", "name": "Vanuatu"},
    "679": {"iso": "FJ", "name": "Fiji"},
    "680": {"iso": "PW", "name": "Palau"},
    "682": {"iso": "CK", "name": "Cook Islands"},
    "685": {"iso": "WS", "name": "Samoa"},
    "686": {"iso": "KI", "name": "Kiribati"},
    "688": {"iso": "TV", "name": "Tuvalu"},
    "689": {"iso": "PF", "name": "French Polynesia"},
    "691": {"iso": "FM", "name": "Micronesia"},
    "692": {"iso": "MH", "name": "Marshall Islands"},
    "850": {"iso": "KP", "name": "North Korea"},
    "852": {"iso": "HK", "name": "Hong Kong"},
    "853": {"iso": "MO", "name": "Macau"},
    "855": {"iso": "KH", "name": "Cambodia"},
    "856": {"iso": "LA", "name": "Laos"},
    "880": {"iso": "BD", "name": "Bangladesh"},
    "886": {"iso": "TW", "name": "Taiwan"},
    "960": {"iso": "MV", "name": "Maldives"},
    "961": {"iso": "LB", "name": "Lebanon"},
    "962": {"iso": "JO", "name": "Jordan"},
    "963": {"iso": "SY", "name": "Syria"},
    "964": {"iso": "IQ", "name": "Iraq"},
    "965": {"iso": "KW", "name": "Kuwait"},
    "966": {"iso": "SA", "name": "Saudi Arabia"},
    "967": {"iso": "YE", "name": "Yemen"},
    "968": {"iso": "OM", "name": "Oman"},
    "970": {"iso": "PS", "name": "Palestine"},
    "971": {"iso": "AE", "name": "United Arab Emirates"},
    "972": {"iso": "IL", "name": "Israel"},
    "973": {"iso": "BH", "name": "Bahrain"},
    "974": {"iso": "QA", "name": "Qatar"},
    "975": {"iso": "BT", "name": "Bhutan"},
    "976": {"iso": "MN", "name": "Mongolia"},
    "977": {"iso": "NP", "name": "Nepal"},
    "992": {"iso": "TJ", "name": "Tajikistan"},
    "993": {"iso": "TM", "name": "Turkmenistan"},
    "994": {"iso": "AZ", "name": "Azerbaijan"},
    "995": {"iso": "GE", "name": "Georgia"},
    "996": {"iso": "KG", "name": "Kyrgyzstan"},
    "998": {"iso": "UZ", "name": "Uzbekistan"},
}

COUNTRY_DB_ISOS = frozenset(str(data.get("iso", "")).upper() for data in COUNTRY_DB.values())

# ISO (2 letter) -> premium flag emoji id, built from the default pack above.
FLAG_ISO_TO_EMOJI_ID = {}
for _flag_char, _flag_id in FLAG_CUSTOM_EMOJI_IDS.items():
    if len(_flag_char) == 2 and all("\U0001F1E6" <= _ch <= "\U0001F1FF" for _ch in _flag_char):
        _iso_code = "".join(chr(ord(_ch) - 0x1F1E6 + 65) for _ch in _flag_char)
        FLAG_ISO_TO_EMOJI_ID[_iso_code] = _flag_id
del _flag_char, _flag_id, _iso_code


def iso_to_flag_emoji(iso):
    """2-letter ISO -> standard flag emoji char (safe, defined early)."""
    try:
        return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in str(iso).upper()[:2])
    except Exception:
        return "🌍"


def flag_emoji_id_for_iso(iso):
    """Premium flag emoji id for a 2-letter ISO code (falls back to the 🚩 default)."""
    return FLAG_ISO_TO_EMOJI_ID.get(str(iso or "").upper(), DEFAULT_FLAG_CUSTOM_EMOJI_ID)


def flag_premium_html(iso, char=None):
    """<tg-emoji> flag markup for an ISO code."""
    iso = str(iso or "").upper()
    flag_char = char or get_flag_emoji(iso)
    emoji_id = flag_emoji_id_for_iso(iso)
    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{flag_char}</tg-emoji>'
    return flag_char


def seed_flag_emojis(force=False):
    """Fill/refresh bot_settings["premium_flags"] from the default pack.

    force=True  -> every country's id is reset to the pack value (admin override lost)
    force=False -> only missing entries / entries without an id are filled
    Returns (added, updated).
    """
    store = bot_settings.get("premium_flags")
    if not isinstance(store, dict):
        store = {}
        bot_settings["premium_flags"] = store
    added = updated = 0
    for dial_code, info in COUNTRY_DB.items():
        if not isinstance(info, dict):
            continue
        iso = str(info.get("iso", "")).upper()
        if not iso:
            continue
        flag_char = iso_to_flag_emoji(iso)
        emoji_id = flag_emoji_id_for_iso(iso)
        entry = store.get(dial_code)
        if not isinstance(entry, dict):
            store[dial_code] = {
                "char": flag_char,
                "iso": iso,
                "name": info.get("name", iso),
                "id": emoji_id,
            }
            added += 1
            continue
        entry.setdefault("char", flag_char)
        if not entry.get("iso"):
            entry["iso"] = iso
        if not entry.get("name"):
            entry["name"] = info.get("name", iso)
        if force or not entry.get("id"):
            if entry.get("id") != emoji_id:
                updated += 1
            entry["id"] = emoji_id
    return added, updated



DEFAULT_CUSTOM_MESSAGES = {
    "start": {"text": f"{PEM['hi']} Welcome! Please choose an option from the menu below:", "buttons": []},
    "get_number": {"text": f"{PEM['pin']} Select a service:", "buttons": []},
    "select_country": {"text": f"📌 Select a country for {{service}}:", "buttons": []}, 
    "search_number": {"text": f"{PEM['num']} <b>Search Number</b>\n\nEnter 3 to 9 digits to search for a number (e.g., 880, 9227373):", "buttons": []},
    "traffic": {"text": f"{PEM['graph']} <b>Traffic Overview</b>\n\n{PEM['ok']} Available Numbers: {{avail}}\n{PEM['rocket']} Assigned Numbers: {{assigned}}", "buttons": []},
    "refer": {"text": f"➖➖➖➖➖➖➖\n« {PEM['gift']} REFER & EARN »\n➖➖➖➖➖➖➖\n{PEM['link']} YOUR LINK:\n<code>{{ref_link}}</code>\n➖➖➖➖➖➖➖\n{PEM['user']} TOTAL REFERS: <b>{{total_ref}}</b>\n➖➖➖➖➖➖➖\n{PEM['money']} PER REFER: <b>{{ref_reward}} ৳</b>\n➖➖➖➖➖➖➖", "buttons": []},
    "withdrawal": {"text": "➖➖➖➖➖➖➖\n《 😒 WITHDRAWAL 》\n➖➖➖➖➖➖➖\n👋 Total Otp: {total_otp}\n➖➖➖➖➖➖➖\n🫂 Total Reffer :{total_ref}\n➖➖➖➖➖➖➖\n📅 BALANCE: {bal}৳\n➖➖➖➖➖➖➖\n🔐 MINIMUM: {min_w} ৳\n➖➖➖➖➖➖➖\nSELECT METHOD:", "buttons": []},
    "support": {"text": f"{PEM['msg']} Contact us for any help:", "buttons": []},
    "waiting": {"text": "╔═══════════════╗\n║ 💬 Waiting For SMS...\n╚═══════════════╝", "buttons": []},
    "waiting_expired": {"text": "╔═══════════════╗\n║ 💬 Number Expired\n╚═══════════════╝", "buttons": []}
}

# ==========================================
# Main Menu Buttons (admin editable)
# ==========================================
MENU_ACTION_LABELS = {
    "get_number": "GET NUMBER",
    "search_number": "Search Number",
    "traffic": "TRAFFIC",
    "2fa": "2FA ONLINE",
    "refer": "Refer",
    "withdrawal": "WITHDRAWAL",
    "support": "SUPPORT",
    "admin_panel": "Admin Panel",
}

DEFAULT_BUTTON_EMOJI = {
    "get_number": "5352552689983067014",
    "search_number": "5190645917711114179",
    "traffic": "5353032893096567467",
    "2fa": "5337255927735163754",
    "refer": "5420396762189831222",
    "withdrawal": "5352585194295564660",
    "support": "5420145051336485498",
    "admin_panel": "5420155432272438703",
}

DEFAULT_MENU_BUTTONS = [
    {"label": "GET NUMBER", "emoji": DEFAULT_BUTTON_EMOJI["get_number"], "style": "primary", "action": "get_number", "enabled": True, "admin_only": False},
    {"label": "Search Number", "emoji": DEFAULT_BUTTON_EMOJI["search_number"], "style": "primary", "action": "search_number", "enabled": True, "admin_only": False},
    {"label": "TRAFFIC", "emoji": DEFAULT_BUTTON_EMOJI["traffic"], "style": "success", "action": "traffic", "enabled": True, "admin_only": False},
    {"label": "2FA ONLINE", "emoji": DEFAULT_BUTTON_EMOJI["2fa"], "style": "primary", "action": "2fa", "enabled": True, "admin_only": False},
    {"label": "Refer", "emoji": DEFAULT_BUTTON_EMOJI["refer"], "style": "success", "action": "refer", "enabled": True, "admin_only": False},
    {"label": "WITHDRAWAL", "emoji": DEFAULT_BUTTON_EMOJI["withdrawal"], "style": "danger", "action": "withdrawal", "enabled": True, "admin_only": False},
    {"label": "SUPPORT", "emoji": DEFAULT_BUTTON_EMOJI["support"], "style": "primary", "action": "support", "enabled": True, "admin_only": False},
    {"label": "Admin Panel", "emoji": DEFAULT_BUTTON_EMOJI["admin_panel"], "style": "danger", "action": "admin_panel", "enabled": True, "admin_only": True},
]

# Old labels keep working even after a button is renamed or removed.
LEGACY_MENU_ACTION_BY_TEXT = {
    "get number": "get_number",
    "search number": "search_number",
    "traffic": "traffic",
    "2fa online": "2fa",
    "refer": "refer",
    "withdrawal": "withdrawal",
    "support": "support",
    "admin panel": "admin_panel",
}

# Fixed inline buttons that appear during the user flow. Admins can rename
# them and change/remove their premium emoji from the admin panel.
SYSTEM_BUTTON_DEFAULTS = {
    "close": {"text": "Close", "emoji": "5420130255174145507", "style": "danger"},
    "cancel": {"text": "Cancel", "emoji": "5267490665117275176", "style": "danger"},
    "copy_link": {"text": "COPY LINK", "emoji": "5192739271886282680", "style": "success"},
    "otp_group": {"text": "OTP Group", "emoji": "5190447043545438788", "style": "primary"},
    "change_number": {"text": "Change Number", "emoji": "5420155432272438703", "style": "danger"},
    "change_service": {"text": "Change service", "emoji": "5352922460897452503", "style": "primary"},
    "change_country": {"text": "Change country", "emoji": "5336972142066047577", "style": "primary"},
    "gen_2fa": {"text": "Generate 2fa code", "emoji": "5353022963132174959", "style": "success"},
    "contact_support": {"text": "Contact Support", "emoji": "5337302974806922068", "style": "success"},
}


def sys_button(key, **extra):
    """Build an inline button whose label/emoji can be overridden by the admin."""
    base = SYSTEM_BUTTON_DEFAULTS.get(key, {})
    store = bot_settings.get("system_buttons")
    if not isinstance(store, dict):
        store = {}
    override = store.get(key)
    override = override if isinstance(override, dict) else {}
    button = dict(extra)
    button["text"] = str(override.get("text") or extra.get("text") or base.get("text") or "Button")[:64]
    emoji_id = override["emoji"] if "emoji" in override else (extra.get("emoji") or base.get("emoji"))
    if emoji_id:
        button["icon_custom_emoji_id"] = str(emoji_id)
    button.setdefault("style", base.get("style", "primary"))
    return button


# ==========================================
# Local JSON Storage (MongoDB-free)
# ==========================================
# All persistent data is stored on the local filesystem. Set BOT_DATA_DIR if
# you want to keep the files in a different local directory.
try:
    _SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except Exception:
    _SCRIPT_DIR = os.getcwd()
# Default: a "data" folder right next to bot.py, so the data always stays with the bot
# even when the process is started from another working directory.
DATA_DIR = os.environ.get("BOT_DATA_DIR", "").strip() or os.path.join(_SCRIPT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

BOT_STATE_FILE = os.path.join(DATA_DIR, "bot_state.json")
USERS_DB_FILE = os.path.join(DATA_DIR, "users_db.json")
WITHDRAWALS_DB_FILE = os.path.join(DATA_DIR, "withdrawals_db.json")
KNOWN_USERS_FILE = os.path.join(DATA_DIR, "known_users.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
local_db_lock = threading.RLock()

_DATA_FILES = (
    (BOT_STATE_FILE, "{}"),
    (USERS_DB_FILE, "{}"),
    (WITHDRAWALS_DB_FILE, "{}"),
    (KNOWN_USERS_FILE, '{"user_ids": []}'),
)


def ensure_data_storage():
    """Create the data folder and every data file on startup (nothing is lost on first run)."""
    created = []
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception as exc:
        print(f"⚠️ Could not create data folder {DATA_DIR}: {exc}")
    for path, default_text in _DATA_FILES:
        if os.path.exists(path):
            continue
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(default_text)
            created.append(os.path.basename(path))
        except Exception as exc:
            print(f"⚠️ Could not create {path}: {exc}")
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
    except Exception:
        pass
    readme = os.path.join(DATA_DIR, "README.txt")
    if not os.path.exists(readme):
        try:
            with open(readme, "w", encoding="utf-8") as handle:
                handle.write(
                    "Bot data folder\n"
                    "=================\n\n"
                    "bot_state.json    - settings, panels, styles, buttons, numbers, stats\n"
                    "users_db.json     - user balances / OTP counts\n"
                    "withdrawals_db.json - withdraw requests\n"
                    "known_users.json  - user ids for broadcast\n\n"
                    "Admin Panel -> 💾 Backup / Restore:\n"
                    "  📥 Download Data File  -> one JSON file with everything\n"
                    "  📤 Import Old Data     -> send that file back to merge old data into this bot\n"
                )
        except Exception:
            pass
    print(f"📁 Data folder ready: {os.path.abspath(DATA_DIR)}" + (f" (created: {', '.join(created)})" if created else ""))
    return created


ensure_data_storage()

bot_settings = {
    "admins": [OWNER_ID],
    "panels": [], 
    "fw_groups": [], 
    "otp_link": "https://t.me/LiveOtpChatZone",
    "console_to_group": True,
    "withdraw_on": True,
    "min_withdraw": 30.0,
    "otp_reward": 0.1,
    "refer_reward": 0.2,
    "cooldown": 10,
    "num_req": 1,
    "support_link": "https://t.me/Ariyan_Ahamed_Ari",
    "w_methods": ["Binance", "Nagad", "bKash"],
    "w_group": "", 
    
    "fj_on": False,
    "fj_channels": [], 
    "premium_flags": {
        "1": {"char": "🇺🇸", "iso": "US", "name": "United States", "id": "5294244076533600593"},
        "880": {"char": "🇧🇩", "iso": "BD", "name": "Bangladesh", "id": "5291824687096027834"},
        "91": {"char": "🇮🇳", "iso": "IN", "name": "India", "id": "5291933173674957761"},
        "92": {"char": "🇵🇰", "iso": "PK", "name": "Pakistan", "id": "5291825606219029010"},
        "44": {"char": "🇬🇧", "iso": "GB", "name": "United Kingdom", "id": "5293993521026453119"}
    },
    "premium_apps": {
        "FACEBOOK": {"char": "📘", "id": "6217508414193409446", "name": "Facebook"},
        "INSTAGRAM": {"char": "📷", "id": "6217644551771790254", "name": "Instagram"},
        "TIKTOK": {"char": "🎵", "id": "6217225264179453559", "name": "TikTok"},
        "WHATSAPP": {"char": "💬", "id": "6217506429918518926", "name": "WhatsApp"},
        "IMO": {"char": "📞", "id": "5337155807752524558", "name": "Imo"},
        "GOOGLE": {"char": "🌐", "id": "5335010201005231986", "name": "Google"}
    },
    # deepcopy: a shallow copy would let admin edits mutate DEFAULT_CUSTOM_MESSAGES
    "custom_messages": deepcopy(DEFAULT_CUSTOM_MESSAGES),
    "menu_buttons": deepcopy(DEFAULT_MENU_BUTTONS),
    "menu_buttons_per_row": 2,
    "system_buttons": {},
    "migrations": {},
    "otp_styles": [],
    "otp_style_group": "border",
    "otp_style_user": "border",
    "premium_emoji_on": False,
    "waiting_buttons": {},
}

# Pristine copy of the defaults above — "Reset all data" restores exactly this.
_FACTORY_BOT_SETTINGS = deepcopy(bot_settings)


nexa_assigned_numbers = {} 
voltx_assigned_numbers = {}  # 🌟 Panel number tracking
MRSXSMS_PANEL_TYPE = "MRSXSMS Panel"
MRSXSMS_DEFAULT_BASE_URL = "https://mrsxsms.up.railway.app"
MRSXSMS_DEFAULT_API_KEY = "Z2R6FB9YH9CO"
MAIN_CATEGORY_QUERIES = ("Facebook", "WhatsApp", "Instagram", "Telegram")
MAIN_CATEGORY_DISPLAY_NAMES = {
    "facebook": "Facebook",
    "whatsapp": "WhatsApp",
    "instagram": "Instagram",
    "telegram": "Telegram",
}

TRAFFIC_SERVICES = (
    ("Facebook", "📘"),
    ("Instagram", "📷"),
    ("WhatsApp", "💬"),
    ("Imo", "📞"),
    ("TikTok", "🎵"),
)

def normalize_mrsxsms_base_url(url):
    """Force HTTPS and the host-root base for the MRSXSMS panel.

    The panel redirects HTTP to HTTPS with a 301, which turns a POST claim
    into a GET and answers 405. The API also documents /api/v1 as its base,
    while this bot uses the legacy /api/getnum endpoints from the host root.
    """
    value = str(url or "").strip().rstrip("/")
    if not value:
        return ""
    if value.lower().startswith("http://mrsxsms.up.railway.app"):
        value = "https://" + value[len("http://"):]
    if value.lower().endswith("/api/v1"):
        value = value[: -len("/api/v1")]
    return value.rstrip("/")
NUMBER_API_PANEL_TYPES = {MRSXSMS_PANEL_TYPE}
total_assigned_stats = 0
processed_otps = set()
processed_otps_order = deque()  # FIFO eviction — prevents duplicate OTP delivery after clear
recent_traffic = []
user_banned_cache = {}
otp_received_numbers = set()
OTP_RECEIVED_CAP = 5000  # 🌟 Memory cap — prevents unbounded growth on long-running hosts
otp_received_order = deque()  # tracks insertion order so we can evict the oldest entries

def panel_status(panel):
    """Panel status with a safe default (old / imported panels may not have one)."""
    if not isinstance(panel, dict):
        return "OFF"
    return str(panel.get("status") or "OFF").upper()


def panel_name(panel):
    if not isinstance(panel, dict):
        return "Panel"
    return str(panel.get("name") or "Panel")


def panel_type(panel):
    if not isinstance(panel, dict):
        return "Manual Panel"
    return str(panel.get("type") or "Manual Panel")


def group_buttons(group):
    """Custom buttons of an OTP group, created on demand."""
    if not isinstance(group, dict):
        return []
    buttons = group.get("buttons")
    if not isinstance(buttons, list):
        buttons = []
        group["buttons"] = buttons
    return buttons


def is_number_api_panel(panel):
    return panel.get("type") in NUMBER_API_PANEL_TYPES

def get_number_panel_headers(panel):
    api_key = panel.get("api_key", "").strip()
    return {"Content-Type": "application/json", "X-API-Key": api_key}

def get_number_panel_url(panel, endpoint):
    base_url = normalize_mrsxsms_base_url(panel.get("base_url", ""))
    configured_url = panel.get(endpoint, "").strip()
    if configured_url:
        if configured_url.lower().startswith("http://mrsxsms.up.railway.app"):
            configured_url = "https://" + configured_url[len("http://"):]
        return configured_url
    defaults = {
        "getnum_url": "/api/getnum",
        "getmsg_url": "/api/success-otp-info",
        "traffic_url": "/api/console",
        "services_url": "/api/v1/services",
    }
    return f"{base_url}{defaults[endpoint]}" if base_url else ""

def fetch_mrsxsms_service_catalog(panel):
    """Return {service: {country: [ranges]}} from an MRSXSMS panel."""
    if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
        return {}, "Not an MRSXSMS panel."
    base_url = normalize_mrsxsms_base_url(panel.get("base_url", ""))
    api_key = str(panel.get("api_key", "")).strip()
    if not base_url or not api_key:
        return {}, "Panel Base URL / API Key is not set."
    if base_url != str(panel.get("base_url", "")).strip():
        panel["base_url"] = base_url

    urls = [get_number_panel_url(panel, "services_url")]
    legacy_url = f"{base_url}/api/services"
    if legacy_url.rstrip("/") != urls[0].rstrip("/"):
        urls.append(legacy_url)

    payload = None
    last_error = ""
    for url in urls:
        try:
            response = requests.get(url, headers=get_number_panel_headers(panel), timeout=15)
            if response.status_code != 200:
                last_error = f"HTTP {response.status_code}"
                continue
            payload = response.json()
            break
        except Exception as exc:
            last_error = str(exc)[:120]
    if payload is None:
        return {}, last_error or "Panel returned no services."

    service_items = []
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            service_items = data.get("services") or []
        elif isinstance(data, list):
            service_items = data
        if not service_items:
            service_items = payload.get("services") or []
    elif isinstance(payload, list):
        service_items = payload

    built = {}
    for service_item in service_items:
        if not isinstance(service_item, dict):
            continue
        service_name = str(
            service_item.get("service")
            or service_item.get("name")
            or service_item.get("sid")
            or ""
        ).strip()
        if not service_name:
            continue
        countries = service_item.get("countries") or service_item.get("ranges") or []
        if isinstance(countries, dict):
            country_items = [
                {"country": name, **(info if isinstance(info, dict) else {})}
                for name, info in countries.items()
            ]
        else:
            country_items = countries
        country_map = built.setdefault(service_name, {})
        for country_item in country_items:
            if isinstance(country_item, str):
                country_name = country_item.strip()
                range_value = country_name
            elif isinstance(country_item, dict):
                country_name = str(country_item.get("country") or country_item.get("name") or "").strip()
                range_value = str(country_item.get("range") or country_item.get("prefix") or country_name).strip()
            else:
                continue
            if not country_name or not range_value:
                continue
            ranges = country_map.setdefault(country_name, [])
            if range_value not in ranges:
                ranges.append(range_value)

    if not built:
        return {}, "Panel returned no services."
    return built, ""


def _merge_panel_service_countries(panel, service_name, countries):
    merged = panel.get("services") if isinstance(panel.get("services"), dict) else {}
    target = merged.setdefault(service_name, {})
    for country_name, ranges in (countries or {}).items():
        existing = target.get(country_name)
        if isinstance(existing, list):
            for range_value in ranges or []:
                if range_value not in existing:
                    existing.append(range_value)
        else:
            target[country_name] = list(ranges or [])
    panel["services"] = merged


def import_mrsxsms_panel_service(panel, service_query, catalog=None):
    """Import one service (and every country) from the live panel catalog."""
    if catalog is None:
        built, error = fetch_mrsxsms_service_catalog(panel)
        if error:
            return [], 0, error
    else:
        built = catalog
    query = normalize_lookup_name(service_query)
    if not query:
        return [], 0, "Service name is empty."

    exact = [name for name in built if normalize_lookup_name(name) == query]
    matches = exact or [
        name for name in built
        if query in normalize_lookup_name(name) or normalize_lookup_name(name) in query
    ]
    if not matches:
        return [], 0, f"Service '{service_query}' was not found on the panel."

    # The live catalog can contain the same service twice with different
    # casing (FACEBOOK / Facebook). Merge those into one clean entry.
    grouped = {}
    for service_name in matches:
        key = normalize_lookup_name(service_name)
        display_name = MAIN_CATEGORY_DISPLAY_NAMES.get(key) or canonical_service_name(service_name)
        group = grouped.setdefault(key, {"name": display_name, "countries": {}})
        for country_name, ranges in (built[service_name] or {}).items():
            target = group["countries"].setdefault(country_name, [])
            for range_value in ranges or []:
                if range_value not in target:
                    target.append(range_value)

    imported = []
    country_total = 0
    visible_services = _panel_visible_services(panel)
    visible_countries = panel.get("visible_countries")
    if not isinstance(visible_countries, dict):
        visible_countries = {}
        panel["visible_countries"] = visible_countries

    for group in grouped.values():
        service_name = group["name"]
        _merge_panel_service_countries(panel, service_name, group["countries"])
        if not any(normalize_lookup_name(item) == normalize_lookup_name(service_name) for item in visible_services):
            visible_services.append(service_name)
            panel["visible_services"] = visible_services

        country_names = list((panel.get("services", {}).get(service_name) or {}).keys())
        visible_now = [str(item) for item in (visible_countries.get(service_name) or []) if str(item)]
        for country in country_names:
            if not any(country_names_equal(country, item) for item in visible_now):
                visible_now.append(country)
        visible_countries[service_name] = visible_now

        imported.append(service_name)
        country_total += len(country_names)

    panel["services_synced_at"] = time.time()
    panel["services_sync_error"] = ""
    return imported, country_total, ""


def ensure_mrsxsms_main_categories(panel, force=False):
    """Import and show the main categories once per panel."""
    if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
        return []
    if not force and panel.get("main_categories_seeded"):
        return []
    built, error = fetch_mrsxsms_service_catalog(panel)
    if error:
        return []
    added = []
    for query in MAIN_CATEGORY_QUERIES:
        imported, _country_count, _error = import_mrsxsms_panel_service(panel, query, catalog=built)
        added.extend(imported)
    panel["main_categories_seeded"] = True
    return added


def refresh_mrsxsms_panel_services(panel):
    """Refresh ranges/countries of services already added — never adds new ones."""
    built, error = fetch_mrsxsms_service_catalog(panel)
    if error:
        return 0, 0, error
    stored = panel.get("services") if isinstance(panel.get("services"), dict) else {}
    updated = 0
    country_total = 0
    for service_name in list(stored.keys()):
        country_total += len(stored.get(service_name) or {})
        matched = False
        for catalog_name, countries in built.items():
            if service_names_equal(catalog_name, service_name):
                _merge_panel_service_countries(panel, service_name, countries)
                matched = True
        if matched:
            updated += 1
    panel["services_synced_at"] = time.time()
    panel["services_sync_error"] = ""
    return updated, country_total, ""


def _auto_sync_panel_services(force=False):
    """Refresh panel service catalogs in the background (throttled)."""
    changed = False
    for panel in bot_settings.get("panels", []):
        if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
            continue
        if not str(panel.get("base_url", "")).strip() or not str(panel.get("api_key", "")).strip():
            continue
        now = time.time()
        last_ok = float(panel.get("services_synced_at", 0) or 0)
        last_try = float(panel.get("services_sync_attempt_at", 0) or 0)
        if not force and (now - last_ok < 300 or now - last_try < 60):
            continue
        panel["services_sync_attempt_at"] = now
        service_count, country_count, error = refresh_mrsxsms_panel_services(panel)
        if error:
            panel["services_sync_error"] = error
        else:
            changed = True
            print(f"🔄 {panel.get('name', 'MRSXSMS')}: refreshed {service_count} added services / {country_count} countries")
    if changed:
        save_db()
    return changed

def get_panel_services(panel, create=False):
    """Return the service/range map owned by one number API panel."""
    services = panel.get("services")
    if not isinstance(services, dict):
        if not create:
            return {}
        services = {}
        panel["services"] = services
    return services

def get_panel_service_items(panel):
    """Return service entries in a stable order for compact callback ids."""
    return list(get_panel_services(panel).items())

def get_panel_country_items(panel, service):
    services = get_panel_services(panel)
    for service_name, countries in services.items():
        if service_names_equal(service_name, service):
            return list((countries or {}).items())
    return []

def _panel_visible_services(panel):
    value = panel.get("visible_services") if isinstance(panel, dict) else None
    return [str(item) for item in value] if isinstance(value, list) else []

def _panel_visible_countries(panel, service):
    value = panel.get("visible_countries") if isinstance(panel, dict) else None
    if not isinstance(value, dict):
        return []
    for key, items in value.items():
        if service_names_equal(key, service):
            return [str(item) for item in items] if isinstance(items, list) else []
    return []

def is_panel_service_hidden(panel, service):
    key = normalize_lookup_name(service)
    return not any(normalize_lookup_name(item) == key for item in _panel_visible_services(panel))

def is_panel_country_hidden(panel, service, country):
    key = normalize_lookup_name(country)
    return not any(
        normalize_lookup_name(item) == key
        for item in _panel_visible_countries(panel, service)
    )

def toggle_panel_service_hidden(panel, service):
    should_show = is_panel_service_hidden(panel, service)
    current = _panel_visible_services(panel)
    key = normalize_lookup_name(service)
    updated = [item for item in current if normalize_lookup_name(item) != key]
    if should_show:
        updated.append(service)
        # First time a service is shown, all of its countries become visible.
        if not _panel_visible_countries(panel, service):
            store = panel.get("visible_countries")
            if not isinstance(store, dict):
                store = {}
                panel["visible_countries"] = store
            for service_name, country_map in get_panel_services(panel).items():
                if service_names_equal(service_name, service):
                    store[service_name] = list((country_map or {}).keys())
                    break
    panel["visible_services"] = updated
    return not is_panel_service_hidden(panel, service)

def toggle_panel_country_hidden(panel, service, country):
    should_show = is_panel_country_hidden(panel, service, country)
    current = _panel_visible_countries(panel, service)
    key = normalize_lookup_name(country)
    updated = [item for item in current if normalize_lookup_name(item) != key]
    if should_show:
        updated.append(country)
        # A visible country must have a visible service.
        services = _panel_visible_services(panel)
        service_key = normalize_lookup_name(service)
        if not any(normalize_lookup_name(item) == service_key for item in services):
            services.append(service)
            panel["visible_services"] = services
    store = panel.get("visible_countries")
    if not isinstance(store, dict):
        store = {}
        panel["visible_countries"] = store
    stored_service = service
    for stored_key in store.keys():
        if service_names_equal(stored_key, service):
            stored_service = stored_key
            break
    if updated:
        store[stored_service] = updated
    else:
        store.pop(stored_service, None)
    return not is_panel_country_hidden(panel, service, country)

def get_number_source_options(service):
    """
    Build every country source separately.

    A country is intentionally not de-duplicated here: the same country from
    two different panels remains two different selectable sources.
    """
    options = []

    for panel_idx, panel in enumerate(bot_settings.get("panels", [])):
        if not is_number_api_panel(panel):
            continue
        for service_name, countries in get_panel_services(panel).items():
            if not service_names_equal(service_name, service):
                continue
            if is_panel_service_hidden(panel, service_name):
                continue
            for country_name, ranges in (countries or {}).items():
                if ranges and not is_panel_country_hidden(panel, service_name, country_name):
                    country = canonical_country_name(country_name)
                    if country:
                        provider = panel.get("type", "Number Panel").replace(" Panel", "")
                        options.append({
                            "country": country,
                            "source": "panel",
                            "panel_idx": panel_idx,
                            "label": panel.get("name") or provider,
                            "provider": provider,
                        })

    return options

def get_number_panel_for_source(panel_idx):
    if panel_idx is None:
        return None
    panels = bot_settings.get("panels", [])
    if not isinstance(panel_idx, int) or not (0 <= panel_idx < len(panels)):
        return None
    panel = panels[panel_idx]
    if not is_number_api_panel(panel):
        return None
    return panel

def get_panel_ranges(panel, service, country):
    for service_name, countries in get_panel_services(panel).items():
        if not service_names_equal(service_name, service):
            continue
        for country_name, ranges in (countries or {}).items():
            if country_names_equal(country_name, country):
                return [str(r).strip() for r in (ranges or []) if str(r).strip()]
    return []

def extract_number_from_getnum(payload, raw_text=""):
    """Pull the claimed number out of any getnum response shape.

    A successful claim must never be thrown away because of response shape.
    """
    found = []

    def push(value):
        if isinstance(value, (str, int)):
            text = str(value).strip()
            if text:
                found.append(text)

    def walk(node, depth=0):
        if depth > 4 or node is None:
            return
        if isinstance(node, dict):
            for key in ("full_number", "fullNumber", "no_plus_number", "number", "phone",
                        "mobile", "msisdn", "num", "phone_number", "activation_number"):
                if key in node:
                    push(node[key])
            for key in ("data", "result", "payload", "response", "numbers", "items", "otp"):
                if key in node:
                    walk(node[key], depth + 1)
        elif isinstance(node, (list, tuple)):
            for item in node[:6]:
                walk(item, depth + 1)
        else:
            push(node)

    walk(payload)
    for value in found:
        digits = re.sub(r"\D", "", value)
        if 8 <= len(digits) <= 16:
            return digits
    if raw_text:
        for match in re.findall(r"\+?\d[\d\s\-]{7,17}", str(raw_text)):
            digits = re.sub(r"\D", "", match)
            if 8 <= len(digits) <= 16:
                return digits
    return ""


def claim_panel_number_by_prefix(prefix):
    """Claim one number from the first ON MRSXSMS panel that accepts this prefix."""
    prefix = re.sub(r"\D", "", str(prefix or ""))
    if not prefix:
        return "", None
    for panel in bot_settings.get("panels", []):
        if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
            continue
        if panel.get("status") != "ON":
            continue
        if not str(panel.get("base_url", "")).strip() or not str(panel.get("api_key", "")).strip():
            continue
        getnum_url = get_number_panel_url(panel, "getnum_url")
        headers = get_number_panel_headers(panel)
        try:
            response = requests.post(getnum_url, json={"prefix": prefix}, headers=headers, timeout=20)
            raw = str(getattr(response, "text", "") or "")
            try:
                payload = response.json()
            except Exception:
                payload = None
            number = extract_number_from_getnum(payload, raw)
            panel["last_getnum_at"] = time.time()
            if number:
                panel["last_getnum_raw"] = raw[:300]
                panel["last_getnum_number"] = number
                panel["last_getnum_count"] = 1
                panel["last_getnum_error"] = ""
                return number, panel
            message = ""
            if isinstance(payload, dict):
                message = str(payload.get("message") or "")
            panel["last_getnum_error"] = message or f"no number in response: {raw[:100]}"
        except Exception as exc:
            panel["last_getnum_error"] = f"network error: {str(exc)[:80]}"
    return "", None


def fetch_numbers_from_number_panel(panel, ranges, count, service=None):
    """Request numbers only from the panel that owns the selected ranges."""
    if not panel or not panel.get("base_url") or not panel.get("api_key"):
        return [], "Panel is not configured or is missing its API key."
    if panel.get("status") != "ON":
        return [], f"Panel '{panel.get('name', 'Selected panel')}' is OFF."
    if not ranges:
        return [], "No range configured for this panel."

    getnum_url = get_number_panel_url(panel, "getnum_url")
    headers = get_number_panel_headers(panel)
    fetched = []
    errors = []

    def fetch_one(_):
        selected_range = str(random.choice(ranges)).strip()
        request_body = {"service": service or "", "range": selected_range}
        try:
            response = requests.post(getnum_url, json=request_body, headers=headers, timeout=15)
        except Exception as exc:
            return None, f"network error: {str(exc)[:80]}", ""
        raw = str(getattr(response, "text", "") or "")
        payload = None
        try:
            payload = response.json()
        except Exception:
            payload = None
        number = extract_number_from_getnum(payload, raw)
        if number:
            return number, "", raw
        if response.status_code != 200:
            return None, f"HTTP {response.status_code}: {raw[:100]}", raw
        message = ""
        if isinstance(payload, dict):
            message = str(payload.get("message") or (payload.get("meta") or {}).get("message") or "")
        return None, (message or f"no number in response: {raw[:100]}"), raw

    with ThreadPoolExecutor(max_workers=min(max(int(count or 1), 1), 5)) as executor:
        futures = [executor.submit(fetch_one, i) for i in range(max(int(count or 1), 1))]
        for future in futures:
            number, error, raw = future.result()
            if number and number not in fetched:
                fetched.append(number)
                panel["last_getnum_raw"] = raw[:300]
                panel["last_getnum_number"] = number
            elif error:
                errors.append(error)
                panel["last_getnum_raw"] = raw[:300]

    panel["last_getnum_at"] = time.time()
    panel["last_getnum_count"] = len(fetched)
    if fetched:
        panel["last_getnum_error"] = ""
        return fetched, ""
    last_error = errors[-1] if errors else "No number available"
    panel["last_getnum_error"] = last_error[:200]
    return [], last_error


def html_to_plain(text):
    """Drop HTML/premium-emoji markup so a plain-text retry can never fail."""
    if not text:
        return ""
    out = re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", str(text), flags=re.S)
    out = re.sub(r"<br\s*/?>", "\n", out, flags=re.I)
    out = re.sub(r"<[^>]+>", "", out)
    return html.unescape(out)


def _safe_telegram_text(text):
    value = "" if text is None else str(text)
    if not value.strip():
        value = "."
    return value[:4096]


def _truncate_callback(value):
    data = str(value)
    raw = data.encode("utf-8")
    if len(raw) <= 64:
        return data
    return raw[:64].decode("utf-8", "ignore")


def sanitize_inline_keyboard(rows, minimal=False):
    """Build a keyboard Telegram can never reject (used as a retry)."""
    clean_rows = []
    action_keys = ("callback_data", "url", "web_app", "login_url",
                   "switch_inline_query", "switch_inline_query_current_chat", "copy_text")
    keep_keys = ("text", "callback_data", "url", "web_app", "login_url",
                 "switch_inline_query", "switch_inline_query_current_chat")
    if not minimal:
        keep_keys = keep_keys + ("copy_text", "icon_custom_emoji_id", "style")
    for row in rows or []:
        if isinstance(row, dict):
            row = [row]
        if not isinstance(row, (list, tuple)):
            continue
        clean_row = []
        for btn in row:
            if not isinstance(btn, dict):
                continue
            item = {k: v for k, v in btn.items() if k in keep_keys}
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            item["text"] = text[:64]
            if "callback_data" in item:
                item["callback_data"] = _truncate_callback(item["callback_data"])
            if "url" in item and not str(item.get("url") or "").strip():
                item.pop("url", None)
            if not any(k in item for k in action_keys):
                item["callback_data"] = "ignore"
            clean_row.append(item)
        if clean_row:
            clean_rows.append(clean_row)
    return {"inline_keyboard": clean_rows[:100]}


def describe_telegram_error(result):
    if not isinstance(result, dict):
        return "no response from Telegram"
    return str(result.get("description") or result.get("error") or "unknown Telegram error")[:200]


def show_inline_message(chat_id, message_id, text, keyboard, panel=None, text_without_buttons=None):
    """Show a message reliably: edit -> sanitized edit -> plain-text edit -> new send.

    Returns (ok, message_id, error, attempt). Never leaves the user with a claimed
    number and no visible message.
    """
    rows = keyboard.get("inline_keyboard", []) if isinstance(keyboard, dict) else (keyboard or [])
    full_kb = {"inline_keyboard": rows}
    plain_text = html_to_plain(text)
    attempts = [
        ("edit#1 full keyboard", "edit", full_kb, text, "HTML"),
        ("edit#2 sanitized keyboard", "edit", sanitize_inline_keyboard(rows, minimal=False), text, "HTML"),
        ("edit#3 plain text", "edit", sanitize_inline_keyboard(rows, minimal=True), plain_text, None),
    ]
    last_error = ""
    if message_id:
        for label, _kind, kbd, body, mode in attempts:
            res = edit_message(chat_id, message_id, body, reply_markup=kbd, parse_mode=mode) if mode else edit_message(chat_id, message_id, body, reply_markup=kbd, parse_mode=None)
            if res.get("ok"):
                return True, message_id, "", label
            last_error = describe_telegram_error(res)
            if "not modified" in last_error.lower():
                return True, message_id, "", label
    send_attempts = [
        ("new message#1", sanitize_inline_keyboard(rows, minimal=False), text, "HTML"),
        ("new message#2 plain", sanitize_inline_keyboard(rows, minimal=True), plain_text, None),
        ("new message#3 text only", None, html_to_plain(text_without_buttons or text), None),
    ]
    for label, kbd, body, mode in send_attempts:
        res = send_message(chat_id, body, reply_markup=kbd, parse_mode=mode) if mode else send_message(chat_id, body, reply_markup=kbd, parse_mode=None)
        if res.get("ok"):
            new_id = (res.get("result") or {}).get("message_id") or message_id
            return True, new_id, last_error, label
        last_error = describe_telegram_error(res)
    if panel is not None:
        panel["last_display_error"] = last_error[:300]
        panel["last_display_error_at"] = time.time()
    print(f"❌ Could not display waiting screen for {chat_id}: {last_error}")
    return False, message_id, last_error, "failed"


def _custom_message_text(key, fallback=""):
    entry = (bot_settings.get("custom_messages") or {}).get(key) or {}
    text = entry.get("text") if isinstance(entry, dict) else None
    if text is None or not str(text).strip():
        text = (DEFAULT_CUSTOM_MESSAGES.get(key) or {}).get("text", fallback)
    return str(text)


def session_numbers_text(session):
    """Numbers formatted for a message body (respects the CC toggle)."""
    session = session or {}
    remove_cc = bool(session.get("remove_cc"))
    parts = []
    for num in session.get("nums", []) or []:
        value = format_waiting_number(num, remove_cc=remove_cc)
        if value:
            parts.append(f"<code>{html.escape(value)}</code>")
    return " · ".join(parts)


def waiting_screen_text(session, force_numbers=False):
    """Waiting screen body.

    The numbers live on the buttons. The text only gets the numbers when
    force_numbers=True (last-resort plain message) or when the admin put the
    {numbers} placeholder inside the editable template.
    """
    session = session or {}
    numbers = session_numbers_text(session)
    template = _custom_message_text("waiting")
    text = (
        str(template)
        .replace("{numbers}", numbers)
        .replace("{count}", str(len(session.get("nums") or [])))
        .replace("{service}", str(session.get("service") or ""))
        .replace("{country}", str(session.get("country") or ""))
    )
    if force_numbers and numbers and "{numbers}" not in str(template):
        text = text.rstrip() + f"\n📱 {numbers}"
    return render_body_text(text)


def waiting_expired_text():
    return render_body_text(_custom_message_text("waiting_expired"))


def _insert_waiting_custom_buttons(kb, session):
    """Append the admin-defined inline buttons of the Waiting message."""
    if not waiting_action_enabled("custom"):
        return kb
    entry = (bot_settings.get("custom_messages") or {}).get("waiting") or {}
    buttons = entry.get("buttons") if isinstance(entry, dict) else None
    if not buttons:
        return kb
    rows = [row for row in (kb or []) if isinstance(row, list)]
    extra = []
    for btn in buttons:
        if not isinstance(btn, dict):
            continue
        item = dict(btn)
        item.setdefault("style", "primary")
        extra.append([item])
    if not extra:
        return rows
    close_index = None
    for idx, row in enumerate(rows):
        if any(isinstance(b, dict) and b.get("callback_data") == "close_msg" for b in row):
            close_index = idx
            break
    if close_index is None:
        return rows + extra
    return rows[:close_index] + extra + rows[close_index:]


def show_waiting_screen(chat_id, message_id, kb, session, panel=None):
    """Render the Waiting-For-SMS screen and keep the real message id."""
    text = waiting_screen_text(session)
    kb = _insert_waiting_custom_buttons(kb, session)
    ok, new_id, error, attempt = show_inline_message(
        chat_id, message_id, text, kb, panel=panel,
        text_without_buttons=waiting_screen_text(session, force_numbers=True),
    )
    store = dict(session or {})
    store["display_attempt"] = attempt
    store["display_error"] = error
    if ok:
        store["msg_id"] = new_id or message_id
        user_active_sessions[chat_id] = store
        if panel is not None:
            panel["last_display_error"] = ""
            panel["last_display_attempt"] = attempt
            panel["last_display_at"] = time.time()
        print(f"✅ Waiting screen shown to {chat_id} via {attempt} (numbers: {', '.join(store.get('nums') or []) or 'none'})")
    else:
        user_active_sessions[chat_id] = store
        if panel is not None:
            panel["last_display_error"] = error[:300]
            panel["last_display_error_at"] = time.time()
    return ok, error


def getnum_probe_text(panel_idx, chat_id):
    """Admin test: claim one number from a panel and show the raw response."""
    panels = bot_settings.get("panels", [])
    if not isinstance(panel_idx, int) or not (0 <= panel_idx < len(panels)):
        return "❌ Panel not found."
    panel = panels[panel_idx]
    if not is_number_api_panel(panel):
        return "❌ This is not an MRSXSMS panel."
    ranges = []
    for _service, countries in get_panel_services(panel).items():
        for _country, values in (countries or {}).items():
            ranges.extend([str(v).strip() for v in (values or []) if str(v).strip()])
    lines = [f"🧪 <b>GET-NUM TEST — {html.escape(str(panel.get('name', 'Panel')))}</b>", "━" * 16]
    if not ranges:
        lines.append("⚠️ No range configured for this panel.")
        lines.append("Add Panel → 🔧 Manage Services → service → country → range first.")
        return render_body_text("\n".join(lines))
    lines.append("⚠️ <i>This asks the panel for 1 real number, so 1 number will be claimed.</i>")
    numbers, error = fetch_numbers_from_number_panel(panel, ranges, 1)
    raw = str(panel.get("last_getnum_raw") or "")
    lines.append(f"🔗 <code>{html.escape(get_number_panel_url(panel, 'getnum_url'))}</code>")
    lines.append(f"📄 Raw: <code>{html.escape(raw[:280] or 'empty response')}</code>")
    if numbers:
        lines.append(f"✅ Parsed number: <code>+{html.escape(numbers[0])}</code>")
    else:
        lines.append(f"❌ No number parsed → <code>{html.escape(str(error)[:160])}</code>")
    lines.append("")
    lines.append("📨 <b>Telegram display test:</b>")
    kb = {"inline_keyboard": [
        [{"text": "← Display test button", "callback_data": "ignore", "style": "success"}],
        otp_group_row(),
    ]}
    ok, _new_id, disp_error, disp_attempt = show_inline_message(chat_id, None, "Display test: bot can show a waiting screen ✅", kb)
    if ok:
        lines.append(f"✅ A test message was shown above ({html.escape(disp_attempt)}) → Telegram side is fine.")
    else:
        lines.append(f"❌ Telegram rejected the message → <code>{html.escape(str(disp_error)[:200])}</code>")
    return render_body_text("\n".join(lines))


def _track_processed_otp(uid):
    """Add a unique_id to processed_otps with FIFO eviction (no dangerous clear())."""
    global processed_otps, processed_otps_order
    processed_otps.add(uid)
    processed_otps_order.append(uid)
    while len(processed_otps_order) > 5000:
        oldest = processed_otps_order.popleft()
        processed_otps.discard(oldest)

def _track_otp_received(num):
    """Add a number to otp_received_numbers with a hard memory cap (FIFO eviction)."""
    global otp_received_numbers, otp_received_order
    if not num or num in otp_received_numbers:
        return
    otp_received_numbers.add(num)
    otp_received_order.append(num)
    while len(otp_received_order) > OTP_RECEIVED_CAP:
        oldest = otp_received_order.popleft()
        otp_received_numbers.discard(oldest)

panel_warmup_done = False

# Track active number sessions to expire them automatically
user_active_sessions = {}

def _apply_state_data(data):
    global bot_settings, total_assigned_stats, recent_traffic, nexa_assigned_numbers, voltx_assigned_numbers, otp_received_numbers, otp_received_order
    saved_settings = data.get("bot_settings", {})
    for key, val in saved_settings.items():
        if key == "custom_messages":
            for m_key, m_val in val.items():
                bot_settings["custom_messages"][m_key] = m_val
        elif key == "premium_apps":
            for app_key, app_val in val.items():
                bot_settings["premium_apps"][app_key] = app_val
        else:
            bot_settings[key] = val

    for m_key, m_val in DEFAULT_CUSTOM_MESSAGES.items():
        if m_key not in bot_settings["custom_messages"]:
            bot_settings["custom_messages"][m_key] = m_val

    # Legacy Nexa/search settings are no longer used by the bot.
    for legacy_key in ("nexa_keys", "search_countries", "nexa_services", "country_otp_rewards"):
        bot_settings.pop(legacy_key, None)

    # Default number request is 1 (one-time migration from old value 3).
    migrations = bot_settings.setdefault("migrations", {})
    if not isinstance(migrations, dict):
        migrations = {}
        bot_settings["migrations"] = migrations
    if not migrations.get("num_req_default_1"):
        bot_settings["num_req"] = 1
        migrations["num_req_default_1"] = True

    # Visibility is an allowlist now: everything is hidden until the admin
    # turns it on. Old hidden-list keys are no longer used.
    for panel in bot_settings.get("panels", []):
        if isinstance(panel, dict):
            panel.pop("hidden_services", None)
            panel.pop("hidden_countries", None)

    # Main menu buttons: keep stored config valid after every upgrade.
    stored_buttons = bot_settings.get("menu_buttons")
    cleaned_buttons = []
    if isinstance(stored_buttons, list):
        for item in stored_buttons:
            if not isinstance(item, dict):
                continue
            action = str(item.get("action", "")).strip()
            if action not in MENU_ACTION_LABELS:
                continue
            button = deepcopy(item)
            button["label"] = str(button.get("label") or MENU_ACTION_LABELS[action]).strip()[:64]
            if not button["label"]:
                button["label"] = MENU_ACTION_LABELS[action]
            if button.get("style") not in ("primary", "success", "danger"):
                button["style"] = "primary"
            button["enabled"] = bool(button.get("enabled", True))
            button["admin_only"] = bool(button.get("admin_only", action == "admin_panel"))
            cleaned_buttons.append(button)
    bot_settings["menu_buttons"] = cleaned_buttons or deepcopy(DEFAULT_MENU_BUTTONS)
    try:
        per_row = int(bot_settings.get("menu_buttons_per_row", 2))
    except (TypeError, ValueError):
        per_row = 2
    bot_settings["menu_buttons_per_row"] = max(1, min(2, per_row))

    total_assigned_stats = data.get("total_assigned_stats", 0)
    recent_traffic = data.get("recent_traffic", [])
    nexa_assigned_numbers = data.get("nexa_assigned_numbers", {})
    voltx_assigned_numbers = data.get("voltx_assigned_numbers", {})
    loaded_otp_nums = data.get("otp_received_numbers", [])
    if len(loaded_otp_nums) > OTP_RECEIVED_CAP:
        loaded_otp_nums = loaded_otp_nums[-OTP_RECEIVED_CAP:]
    otp_received_numbers = set(loaded_otp_nums)
    otp_received_order = deque(loaded_otp_nums)

    migrated = False
    new_fj = []
    for entry in bot_settings.get("fj_channels", []):
        if isinstance(entry, str):
            new_fj.append({"chat_id": entry, "type": "channel", "title": entry, "invite_link": "", "is_private": False})
            migrated = True
        else:
            new_fj.append(entry)
    if migrated:
        bot_settings["fj_channels"] = new_fj

    # Keep each MRSXSMS panel's services/ranges attached to that exact panel.
    panels_migrated = False
    if not isinstance(bot_settings.get("panels"), list):
        bot_settings["panels"] = []
        panels_migrated = True
    for panel in bot_settings.get("panels", []):
        if not isinstance(panel, dict):
            continue
        # Old / imported panel records may miss keys the menus read directly.
        for key, default in (("name", "Panel"), ("type", "Manual Panel"), ("status", "OFF")):
            if key not in panel or panel[key] in (None, ""):
                panel[key] = default
                panels_migrated = True
        if is_number_api_panel(panel) and not isinstance(panel.get("services"), dict):
            panel["services"] = {}
            panels_migrated = True
    # Same for OTP groups: every group needs a style and a buttons list.
    if not isinstance(bot_settings.get("fw_groups"), list):
        bot_settings["fw_groups"] = []
        panels_migrated = True
    for group in bot_settings.get("fw_groups", []):
        if not isinstance(group, dict):
            continue
        if not group.get("style"):
            group["style"] = "auto"
            panels_migrated = True
        if not isinstance(group.get("buttons"), list):
            group["buttons"] = []
            panels_migrated = True
    if panels_migrated:
        save_local_db()

    # One-shot INR -> BDT migration. It must run only once, otherwise every
    # restart would overwrite the admin's own Bengali/৳ texts with defaults.
    migrations = bot_settings.get("migrations")
    if not isinstance(migrations, dict):
        migrations = {}
    if not migrations.get("bdt_text_v1"):
        inr_migrated = False
        old_methods = bot_settings.get("w_methods", [])
        if any(str(m).lower() in ("upi", "paytm") for m in old_methods):
            bot_settings["w_methods"] = ["Binance", "Nagad", "bKash"]
            inr_migrated = True
        cm = bot_settings.get("custom_messages", {})
        for m_key in cm:
            if isinstance(cm[m_key], dict) and "text" in cm[m_key]:
                txt = str(cm[m_key]["text"])
                if "₹" in txt or "INR" in txt:
                    if m_key in DEFAULT_CUSTOM_MESSAGES:
                        cm[m_key]["text"] = DEFAULT_CUSTOM_MESSAGES[m_key]["text"]
                        inr_migrated = True
        if inr_migrated:
            bot_settings["custom_messages"] = cm
            print("🔄 Migrated old INR settings to BDT!")
        migrations["bdt_text_v1"] = True
        bot_settings["migrations"] = migrations
        save_local_db()

    # One-shot: put the default premium flag pack (build r13) in place. Afterwards the
    # admin can freely override flags again without this migration touching them.
    if not migrations.get("flag_emoji_pack_v1"):
        flag_added, flag_updated = seed_flag_emojis(force=True)
        migrations["flag_emoji_pack_v1"] = True
        bot_settings["migrations"] = migrations
        save_local_db()
        print(f"🔄 Default flag emoji pack applied (added {flag_added}, updated {flag_updated})")

    # One-shot: the owner must stay an admin even if an old admins list was imported.
    if not migrations.get("owner_admin_v1"):
        admins = bot_settings.get("admins")
        if not isinstance(admins, list):
            admins = []
        if OWNER_ID not in admins:
            admins.append(OWNER_ID)
        bot_settings["admins"] = admins
        migrations["owner_admin_v1"] = True
        bot_settings["migrations"] = migrations
        save_local_db()


    # One-shot: MRSXSMS panels keep the built-in default base URL / API key
    # unless the admin has already set their own values.
    if not migrations.get("mrsxsms_default_creds_v1"):
        changed = False
        for panel in bot_settings.get("panels", []):
            if isinstance(panel, dict) and panel.get("type") == MRSXSMS_PANEL_TYPE:
                if not str(panel.get("base_url", "")).strip():
                    panel["base_url"] = MRSXSMS_DEFAULT_BASE_URL
                    changed = True
                if not str(panel.get("api_key", "")).strip():
                    panel["api_key"] = MRSXSMS_DEFAULT_API_KEY
                    changed = True
        if changed:
            print("🔄 Applied default MRSXSMS base URL / API key")
        migrations["mrsxsms_default_creds_v1"] = True
        bot_settings["migrations"] = migrations
        save_local_db()

    # One-shot: HTTP redirects turn claim POSTs into GETs (405), so existing
    # MRSXSMS panels are moved to HTTPS and the host-root base.
    if not migrations.get("mrsxsms_https_v1"):
        changed = False
        for panel in bot_settings.get("panels", []):
            if isinstance(panel, dict) and panel.get("type") == MRSXSMS_PANEL_TYPE:
                normalized = normalize_mrsxsms_base_url(panel.get("base_url", ""))
                if normalized and normalized != str(panel.get("base_url", "")).strip():
                    panel["base_url"] = normalized
                    changed = True
        if changed:
            print("🔄 Upgraded MRSXSMS panel URLs to HTTPS")
        migrations["mrsxsms_https_v1"] = True
        bot_settings["migrations"] = migrations
        save_local_db()

def load_db():
    try:
        state_file = BOT_STATE_FILE if os.path.exists(BOT_STATE_FILE) else LEGACY_DB_FILE
        if os.path.exists(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                state_data = json.load(f)
            state_data.pop("_id", None)
            _apply_state_data(state_data)
            if state_file == LEGACY_DB_FILE:
                save_local_db()
                print("🔄 Migrated legacy bot data to local JSON storage.")
        print("✅ Local state loaded successfully!")
    except Exception as e:
        raise RuntimeError(f"Local state load failed: {e}") from e


def _atomic_json_write(path, data):
    """Write JSON safely so a process interruption cannot corrupt the DB file."""
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_path, path)

def save_local_db():
    state_doc = {
        "bot_settings": bot_settings,
        "total_assigned_stats": total_assigned_stats,
        "recent_traffic": recent_traffic,
        "nexa_assigned_numbers": nexa_assigned_numbers,
        "voltx_assigned_numbers": voltx_assigned_numbers,
        "otp_received_numbers": list(otp_received_numbers) if otp_received_numbers else [],
    }
    try:
        with local_db_lock:
            _atomic_json_write(BOT_STATE_FILE, state_doc)
    except Exception as e:
        print(f"⚠️ Local state save failed: {e}")

def save_db():
    save_local_db()

load_db()
try:
    _flag_added, _flag_updated = seed_flag_emojis()
    if _flag_added or _flag_updated:
        print(f"🚩 Default flag pack: {_flag_added} added, {_flag_updated} filled")
        save_local_db()
except Exception as _flag_err:
    print(f"⚠️ Flag pack seed skipped: {_flag_err}")

user_states = {}
temp_data = {}
user_cooldowns = {}
pending_withdrawals = {}

# ==========================================
# Telegram API & Helpers
# ==========================================
tg_session = requests.Session() # 🌟 Keep-Alive Connection (Makes bot 10x faster)

def api_call(method, payload=None):
    url = f"{BASE_URL}/{method}"
    try:
        # 🌟 Added timeout to prevent hanging!
        res = tg_session.post(url, json=payload, timeout=15)
        return res.json()
    except Exception as e:
        return {}

def send_message(chat_id, text, reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "text": _safe_telegram_text(text), "disable_web_page_preview": True}
    if parse_mode: payload["parse_mode"] = parse_mode
    if reply_markup: payload["reply_markup"] = reply_markup
    return api_call("sendMessage", payload)

def send_photo(chat_id, photo_url_or_file_id, caption="", reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "photo": photo_url_or_file_id, "caption": caption, "parse_mode": parse_mode}
    if reply_markup: payload["reply_markup"] = reply_markup
    return api_call("sendPhoto", payload)

def edit_message(chat_id, message_id, text, reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": _safe_telegram_text(text), "disable_web_page_preview": True}
    if parse_mode: payload["parse_mode"] = parse_mode
    if reply_markup: payload["reply_markup"] = reply_markup
    return api_call("editMessageText", payload)

def delete_message(chat_id, message_id):
    return api_call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})

def answer_callback(callback_id, text="", show_alert=False):
    api_call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text, "show_alert": show_alert})

def send_document(chat_id, filename, text_content):
    url = f"{BASE_URL}/sendDocument"
    files = {'document': (filename, text_content)}
    data = {'chat_id': chat_id}
    try: requests.post(url, data=data, files=files, timeout=20)
    except Exception as e:
        print(f"⚠️ send_document failed: {e}")

# 🌟 Local User List for Broadcasts
all_known_users = set()

def sync_users_list():
    global all_known_users
    try:
        if os.path.exists(KNOWN_USERS_FILE):
            with open(KNOWN_USERS_FILE, "r", encoding="utf-8") as f:
                known_data = json.load(f)
            all_known_users = set(str(uid) for uid in known_data.get("user_ids", []))
        if not all_known_users:
            all_known_users = set(str(uid) for uid in globals().get("local_users_db", {}).keys())
        if all_known_users:
            _save_users_list()
    except Exception as e:
        print(f"⚠️ Failed to load known users list: {e}")

def _save_users_list():
    try:
        with local_db_lock:
            _atomic_json_write(KNOWN_USERS_FILE, {"user_ids": sorted(all_known_users)})
    except Exception as e:
        print(f"⚠️ Failed to save known users list: {e}")

def register_user_local(uid):
    uid_str = str(uid)
    if uid_str not in all_known_users:
        all_known_users.add(uid_str)
        _get_local_user(uid)
        # 🌟 Non-blocking background save (Prevents lag)
        threading.Thread(target=_save_users_list, daemon=True).start()


# ==========================================
# 🌟 Local User and Withdrawal Databases
# ==========================================
local_users_db = {}
local_withdrawals_db = {}

def _load_local_users_db():
    global local_users_db, local_withdrawals_db
    try:
        source_file = USERS_DB_FILE if os.path.exists(USERS_DB_FILE) else "users_db.json"
        if os.path.exists(source_file):
            with open(source_file, "r", encoding="utf-8") as f:
                saved_users = json.load(f)
            for uid, user_data in saved_users.items():
                local_users_db[str(uid)] = dict(user_data)
    except Exception as e:
        print(f"⚠️ Failed to load users DB: {e}")
    try:
        source_file = WITHDRAWALS_DB_FILE if os.path.exists(WITHDRAWALS_DB_FILE) else "withdrawals_db.json"
        if os.path.exists(source_file):
            with open(source_file, "r", encoding="utf-8") as f:
                saved_withdrawals = json.load(f)
            for req_id, withdrawal_data in saved_withdrawals.items():
                local_withdrawals_db[str(req_id)] = dict(withdrawal_data)
    except Exception as e:
        print(f"⚠️ Failed to load withdrawals DB: {e}")

def _save_local_users_db():
    try:
        with local_db_lock:
            _atomic_json_write(USERS_DB_FILE, local_users_db)
    except Exception as e:
        print(f"⚠️ Failed to save users DB: {e}")

def _save_local_withdrawals_db():
    try:
        with local_db_lock:
            _atomic_json_write(WITHDRAWALS_DB_FILE, local_withdrawals_db)
    except Exception as e:
        print(f"⚠️ Failed to save withdrawals DB: {e}")

_load_local_users_db()
sync_users_list()

def _get_local_user(user_id):
    uid = str(user_id)
    if uid not in local_users_db:
        local_users_db[uid] = {"user_id": int(user_id), "balance": 0.0, "total_refers": 0, "total_otps": 0, "banned": False, "verified": False}
        threading.Thread(target=_save_local_users_db, daemon=True).start()
    return local_users_db[uid]

def _update_local_user(user_id, updates):
    uid = str(user_id)
    if uid not in local_users_db:
        _get_local_user(user_id)
    local_users_db[uid].update(updates)
    threading.Thread(target=_save_local_users_db, daemon=True).start()

def _increment_local_user(user_id, field, amount):
    uid = str(user_id)
    if uid not in local_users_db:
        _get_local_user(user_id)
    local_users_db[uid][field] = local_users_db[uid].get(field, 0) + amount
    threading.Thread(target=_save_local_users_db, daemon=True).start()

def _local_user_exists(user_id):
    return str(user_id) in local_users_db

def _save_local_withdrawal(req_id, data):
    local_withdrawals_db[req_id] = data
    local_withdrawals_db[req_id]["timestamp"] = time.time()
    threading.Thread(target=_save_local_withdrawals_db, daemon=True).start()

def _update_local_withdrawal(req_id, updates):
    if req_id in local_withdrawals_db:
        local_withdrawals_db[req_id].update(updates)
        threading.Thread(target=_save_local_withdrawals_db, daemon=True).start()

# ==========================================
# 💾 Backup / Restore (download + import old data)
# ==========================================

def _backup_state_doc():
    return {
        "bot_settings": bot_settings,
        "total_assigned_stats": total_assigned_stats,
        "recent_traffic": recent_traffic,
        "nexa_assigned_numbers": nexa_assigned_numbers,
        "voltx_assigned_numbers": voltx_assigned_numbers,
        "otp_received_numbers": list(otp_received_numbers) if otp_received_numbers else [],
    }


def build_backup_bundle():
    """Everything the admin needs, in one JSON document."""
    return {
        "app": "telegram-otp-bot",
        "build": BOT_BUILD,
        "exported_at": time.time(),
        "exported_at_text": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "counts": {
            "users": len(local_users_db),
            "withdrawals": len(local_withdrawals_db),
            "known_users": len(all_known_users),
        },
        "bot_state": _backup_state_doc(),
        "users_db": local_users_db,
        "withdrawals_db": local_withdrawals_db,
        "known_user_ids": sorted(all_known_users),
    }


def backup_file_name():
    return f"bot_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"


def backup_json_text():
    return json.dumps(build_backup_bundle(), ensure_ascii=False, indent=2)


def _backup_split(bundle):
    """Accept our bundle, a raw bot_state.json, or a raw users_db.json."""
    if not isinstance(bundle, dict):
        return {}, {}, {}, []
    state = bundle.get("bot_state") if isinstance(bundle.get("bot_state"), dict) else None
    users = bundle.get("users_db") if isinstance(bundle.get("users_db"), dict) else None
    withdrawals = bundle.get("withdrawals_db") if isinstance(bundle.get("withdrawals_db"), dict) else None
    known = bundle.get("known_user_ids") if isinstance(bundle.get("known_user_ids"), list) else []
    if state is None and isinstance(bundle.get("bot_settings"), dict):
        state = bundle
    if users is None and isinstance(bundle.get("users"), dict):
        users = bundle["users"]
    # A bare users_db.json has only numeric keys.
    if users is None and state is None and bundle and all(str(k).isdigit() for k in bundle.keys()):
        users = bundle
    return state or {}, users or {}, withdrawals or {}, known


def _list_item_identity(item):
    """How to recognise the same panel / group / style / number inside a list."""
    if isinstance(item, dict):
        for field in ("chat_id", "id", "name"):
            value = item.get(field)
            if value not in (None, ""):
                return (field, str(value))
        try:
            return ("json", json.dumps(item, sort_keys=True, ensure_ascii=False, default=str))
        except Exception:
            return ("repr", repr(item))
    return ("value", str(item))


def _merge_dict_fill(target, source, depth=0):
    """Add everything that is missing in `target`; current values are never overwritten.

    This is a pure ADD operation: nothing in `target` is ever removed or replaced, so an
    import can never wipe a balance, a withdraw record or a setting.
    """
    added = kept = 0
    if not isinstance(target, dict) or not isinstance(source, dict):
        return 0, 0
    for key, value in source.items():
        if key in ("migrations", "_id"):
            continue
        if key not in target or target[key] in (None, "", [], {}):
            target[key] = deepcopy(value)
            added += 1
        elif isinstance(target[key], dict) and isinstance(value, dict) and depth < 1:
            sub_added, sub_kept = _merge_dict_fill(target[key], value, depth + 1)
            added += sub_added
            kept += sub_kept
        elif isinstance(target[key], list) and isinstance(value, list):
            if key == "admins":
                # admin list is the only list that is always merged (never lose an admin)
                existing = {_list_item_identity(item) for item in target[key]}
                for item in value:
                    identity = _list_item_identity(item)
                    if identity in existing:
                        kept += 1
                        continue
                    target[key].append(deepcopy(item))
                    existing.add(identity)
                    added += 1
            else:
                # Existing settings / UI lists are never modified by an import.
                kept += len(value)
        else:
            kept += 1
    return added, kept


def import_backup_bundle(bundle):
    """Merge an old backup into the running bot (old data is ADDED, nothing is deleted)."""
    state, users, withdrawals, known = _backup_split(bundle)
    report = {
        "settings_added": 0, "settings_kept": 0,
        "users_added": 0, "users_merged": 0,
        "withdrawals_added": 0, "withdrawals_skipped": 0,
        "known_users_added": 0,
        "source_build": (bundle or {}).get("build") if isinstance(bundle, dict) else "",
        "source_exported": (bundle or {}).get("exported_at_text", "") if isinstance(bundle, dict) else "",
    }

    backup_settings = state.get("bot_settings") if isinstance(state.get("bot_settings"), dict) else {}
    if backup_settings:
        report["settings_added"], report["settings_kept"] = _merge_dict_fill(bot_settings, backup_settings)

    for uid, data in (users or {}).items():
        uid = str(uid)
        if not isinstance(data, dict):
            continue
        if uid not in local_users_db:
            local_users_db[uid] = dict(data)
            local_users_db[uid].setdefault("user_id", int(uid) if uid.isdigit() else uid)
            report["users_added"] += 1
        else:
            current = local_users_db[uid]
            for key, value in data.items():
                # Never overwrite what this bot already has (balance, OTP count, ban state).
                if key not in current or current[key] in (None, "", [], {}):
                    current[key] = value
            report["users_merged"] += 1

    for req_id, data in (withdrawals or {}).items():
        req_id = str(req_id)
        if not isinstance(data, dict):
            continue
        if req_id in local_withdrawals_db:
            report["withdrawals_skipped"] += 1
        else:
            local_withdrawals_db[req_id] = dict(data)
            report["withdrawals_added"] += 1

    for number in state.get("otp_received_numbers") or []:
        otp_received_numbers.add(number) if isinstance(otp_received_numbers, set) else None

    for uid in known:
        uid = str(uid)
        if uid not in all_known_users:
            all_known_users.add(uid)
            report["known_users_added"] += 1

    save_local_db()
    _save_local_users_db()
    _save_local_withdrawals_db()
    try:
        _save_users_list()
    except Exception:
        pass
    try:
        rebuild_pending_withdrawals()
    except Exception as exc:
        print(f"⚠️ Could not rebuild pending withdrawals after import: {exc}")
    return report


def reset_all_data():
    """Factory reset: the bot starts up exactly like the very first time.

    Every user, balance, withdrawal, style, button change and setting is
    removed. The owner (OWNER_ID) stays admin so the bot can still be controlled.
    """
    global total_assigned_stats
    with local_db_lock:
        bot_settings.clear()
        bot_settings.update(deepcopy(_FACTORY_BOT_SETTINGS))
        bot_settings["admins"] = [OWNER_ID]
        bot_settings["premium_flags"] = {}
        bot_settings["migrations"] = {"bdt_text_v1": True, "flag_emoji_pack_v1": True}

        users_before = len(local_users_db)
        withdrawals_before = len(local_withdrawals_db)
        known_before = len(all_known_users)

        local_users_db.clear()
        local_withdrawals_db.clear()
        pending_withdrawals.clear()
        all_known_users.clear()
        user_states.clear()
        temp_data.clear()
        user_cooldowns.clear()
        nexa_assigned_numbers.clear()
        voltx_assigned_numbers.clear()
        recent_traffic.clear()
        processed_otps.clear()
        processed_otps_order.clear()
        otp_received_numbers.clear()
        otp_received_order.clear()
        user_banned_cache.clear()
        total_assigned_stats = 0

    reset_random_style_history()
    seed_flag_emojis(force=True)
    save_local_db()
    _save_local_users_db()
    _save_local_withdrawals_db()
    _save_users_list()
    return {
        "users": users_before,
        "withdrawals": withdrawals_before,
        "known_users": known_before,
        "styles": len(get_custom_otp_styles()),
    }


def backup_reset_text(step=1, notice=""):
    lines = []
    if notice:
        lines.extend([notice, ""])
    lines.append("⚠️ <b>RESET ALL DATA</b>")
    lines.append("\u2501" * 16)
    lines.append("এতে <b>সবকিছু</b> মুছে যাবে:")
    lines.append("• সব ইউজার, ব্যালেন্স, OTP হিস্ট্রি")
    lines.append("• সব withdraw (pending সহ)")
    lines.append("• সব নাম্বার ফাইল ও নাম্বার")
    lines.append("• সব প্যানেল, গ্রুপ, স্টাইল, বাটন, সেটিংস")
    lines.append("• ব্রডকাস্ট লিস্ট, স্ট্যাটস")
    lines.append("")
    lines.append(f"🔒 শুধু আপনি (<code>{OWNER_ID}</code>) অ্যাডমিন থাকবেন।")
    lines.append(f"💾 আপনার আগের ব্যাকআপ ফাইল থাকলে পরে 📤 Import Old Data দিয়ে ফিরিয়ে আনতে পারবেন।")
    lines.append("")
    if step <= 1:
        lines.append("👉 <b>ধাপ ১/২</b> — নিশ্চিত? নিচের বাটনে চাপ দিন।")
    else:
        lines.append("👉 <b>ধাপ ২/২</b> — একদম শেষ নিশ্চিতকরণ। এই বাটনে চাপ দিলেই ডাটা মুছে যাবে।")
    return render_body_text("\n".join(lines))


def backup_reset_keyboard(step=1):
    if step <= 1:
        return {"inline_keyboard": [
            [{"text": "⚠️ Yes, I want to reset (1/2)", "callback_data": "backup_reset_1", "style": "danger"}],
            [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "backup_menu", "style": "primary"}],
        ]}
    return {"inline_keyboard": [
        [{"text": "🗑 CONFIRM — DELETE EVERYTHING (2/2)", "callback_data": "backup_reset_2", "style": "danger"}],
        [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "backup_menu", "style": "primary"}],
    ]}


def backup_menu_text(notice=""):
    def size_of(path):
        try:
            return os.path.getsize(path)
        except Exception:
            return 0

    def human(num):
        for unit in ("B", "KB", "MB", "GB"):
            if num < 1024 or unit == "GB":
                return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
            num /= 1024.0

    lines = []
    if notice:
        lines.extend([notice, ""])
    lines.append(f"{PEM['file']} <b>BACKUP / RESTORE</b>")
    lines.append("\u2501" * 16)
    lines.append(f"📂 Folder: <code>{html.escape(os.path.abspath(DATA_DIR))}</code>")
    lines.append("")
    for path, _default in _DATA_FILES:
        lines.append(f"• <code>{os.path.basename(path)}</code> — {human(size_of(path))}")
    lines.append("")
    lines.append(f"{PEM['user']} Users: <b>{len(local_users_db)}</b> · "
                 f"{PEM['money']} Withdrawals: <b>{len(local_withdrawals_db)}</b>")
    lines.append(f"{PEM['file']} Backup size: <b>{human(len(backup_json_text().encode('utf-8')))}</b>")
    lines.append("")
    lines.append("📥 <b>Download Data File</b> — সব ডাটা এক ফাইলে নামবে")
    lines.append("📤 <b>Import Old Data</b> — পুরনো ফাইল পাঠালে আগের ডাটা এখানে যোগ হবে")
    return render_body_text("\n".join(lines))


def backup_menu_keyboard():
    return {"inline_keyboard": [
        [{"text": "📥 Download Data File", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "backup_download", "style": "success"}],
        [{"text": "📤 Import Old Data", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "backup_import", "style": "primary"}],
        [{"text": "🗑 Reset All Data", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "backup_reset", "style": "danger"}],
        [{"text": "♻️ Refresh", "icon_custom_emoji_id": "5192812028632274956", "callback_data": "backup_menu", "style": "primary"},
         {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}],
    ]}


def backup_import_report_text(report):
    lines = [f"{PEM['ok']} <b>OLD DATA IMPORTED</b>", "\u2501" * 16]
    if report.get("source_build") or report.get("source_exported"):
        lines.append(f"📦 Source: build <b>{html.escape(str(report.get('source_build') or '?'))}</b>"
                     + (f" · {html.escape(str(report.get('source_exported')))}" if report.get("source_exported") else ""))
        lines.append("")
    lines.append(f"{PEM['user']} Users added: <b>{report['users_added']}</b> (merged: {report['users_merged']})")
    lines.append(f"{PEM['money']} Withdrawals added: <b>{report['withdrawals_added']}</b> (already there: {report['withdrawals_skipped']})")
    lines.append(f"{PEM['gear']} Settings merged: <b>{report['settings_added']}</b> (kept current: {report['settings_kept']})")
    if report.get("known_users_added"):
        lines.append(f"📢 Broadcast list: +{report['known_users_added']}")
    lines.append("")
    lines.append("<i>Nothing was deleted — old data was added on top of the current data.</i>")
    return render_body_text("\n".join(lines))


def broadcast_copymessage(from_chat_id, msg_id):
    success = 0
    failed = 0
    users = list(all_known_users)
    
    # 🌟 Dedicated Connection Pool for Broadcast (Fixes Port Exhaustion & Network Lag)
    b_session = requests.Session()
    url = f"{BASE_URL}/copyMessage"
    
    for user_id in users:
        payload = {"chat_id": user_id, "from_chat_id": from_chat_id, "message_id": msg_id}
        try:
            res = b_session.post(url, json=payload, timeout=5).json()
            if res.get("ok"): success += 1
            else: failed += 1
        except:
            failed += 1
        time.sleep(0.035) # Safe speed (28 msgs/sec) to prevent Telegram Ban
        
    send_message(from_chat_id, render_body_text(f"📢 <b>Broadcast Completed!</b>\n✅ Success: {success}\n❌ Failed: {failed}\n👥 Total Sent: {len(users)}"))

def render_body_text(text):
    if not text: return str(text)
    parts = re.split(r'(<tg-emoji.*?</tg-emoji>)', str(text))
    for i in range(len(parts)):
        if not parts[i].startswith('<tg-emoji'):
            for normal_emj, prem_id in GLOBAL_BODY_EMOJIS.items():
                if normal_emj in parts[i]:
                    parts[i] = parts[i].replace(normal_emj, f'<tg-emoji emoji-id="{prem_id}">{normal_emj}</tg-emoji>')
    return "".join(parts)

def extract_premium_html(msg):
    text = msg.get("text", msg.get("caption", ""))
    entities = msg.get("entities", msg.get("caption_entities", []))
    if not entities: return text
    try:
        b_text = text.encode('utf-16-le')
        c_entities = [e for e in entities if e.get("type") == "custom_emoji"]
        c_entities.sort(key=lambda x: x["offset"], reverse=True)
        for ent in c_entities:
            offset = ent["offset"] * 2
            length = ent["length"] * 2
            eid = ent["custom_emoji_id"]
            emoji_char = b_text[offset:offset+length].decode('utf-16-le')
            html_tag = f'<tg-emoji emoji-id="{eid}">{emoji_char}</tg-emoji>'
            replacement = html_tag.encode('utf-16-le')
            b_text = b_text[:offset] + replacement + b_text[offset+length:]
        return b_text.decode('utf-16-le')
    except Exception as e:
        return text 

def get_flag_info_from_num(num):
    clean = num.replace("+", "").replace(" ", "")
    sorted_codes = sorted(bot_settings.get("premium_flags", {}).keys(), key=len, reverse=True)
    for code in sorted_codes:
        if clean.startswith(code):
            data = bot_settings["premium_flags"][code]
            return data["char"], data.get("iso", "XX"), data.get("id")
    return "🌍", "XX", None

def get_flag_and_code(num):
    char, iso, _ = get_flag_info_from_num(num)
    return char, iso

def get_flag_info_html(num_or_iso):
    if len(num_or_iso) == 2:
        for code, data in bot_settings.get("premium_flags", {}).items():
            if data.get("iso") == num_or_iso:
                eid = data.get("id")
                char = data.get("char")
                if eid: return f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
                return char
        return "🌍"
        
    char, _, eid = get_flag_info_from_num(num_or_iso)
    if eid:
        return f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
    return char

def mask_number(num, user_id=None):
    clean = num.replace("+", "").replace(" ", "")
    tag = "MSI"
    if len(clean) > 6: return f"{clean[:3]}✦{tag}✦{clean[-3:]}"
    elif len(clean) > 2: return f"{clean[:1]}✦{tag}✦{clean[-1:]}"
    return clean

# ==========================================
# 🌟 ADVANCED SERVICE & LANGUAGE DETECTION
# ==========================================

SERVICE_SMS_KEYWORDS = {
    # 🟢 Social Media & Chat (Added Arabic Keywords)
    "whatsapp": ["whatsapp", "wa", "wap", "w/a", "whatsapp business", "wa.me", "wa code", "wh", "واتساب", "واتساپ", "واٹس ایپ", "व्हाट्सएप", "वाट्सएप", "वॉट्सऐप", "व्हाट्सप्प", "হোয়াটসঅ্যাপ", "হোটসঅ্যাপ", "ватсап", "уотсап", "вотсап", "ватс апп", "వాట్సాప్", "വാട്‌സ്ആപ്പ്", "வாட்ஸ்அப்", "ವಾಟ್ಸಾಪ್", "વોટ્સએપ", "ਵਟਸਐਪ", "ହ୍ଵାଟସ୍ ଆପ୍", "වට්ස්ඇප්", "วอตส์แอปป์", "วอทส์แอพ", "ဝက်စ်အက်ပ်", "វ៉តសាប់", "ວອດແອັບ", "ワッツアップ", "왓츠앱", "whatsapp的", "whatsapp验证码", "וואטסאפ", "γουάτσαπ", "ዋትስአፕ", "ვოთსאფი", "վոթսափ"],
    "facebook": ["facebook", "fb", "meta", "fbook", "fb code", "facebook code", "فيسبوك", "فيس بوك"],
    "instagram": ["instagram", "insta", "ig", "ig code", "instagram code", "انستغرام", "انستقرام"],
    "telegram": ["telegram", "tg", "tele", "telegram code", "tg code", "t.me", "تيليجرام", "تليجرام"],
    "tiktok": ["tiktok", "tik tok", "tikvideo", "tiktok code", "tik code", "تيك توك"],
    "snapchat": ["snapchat", "snap", "snap code", "سناب شات"],
    "twitter": ["twitter", "x.com", "x code", "twitter code", "تويتر"],
    "discord": ["discord", "discord code", "ديسكورد"],
    "viber": ["viber", "viber code", "فايبر"],
    "line": ["line", "line code", "line verification", "لاين"],
    "wechat": ["wechat", "we chat", "wechat code", "وي تشات"],
    "signal": ["signal", "signal code", "سيجنال"],
    "linkedin": ["linkedin", "linked in", "لينكد إن"],
    "imo": ["imo", "imo code", "imo verification", "ايمو"],
    "kakaotalk": ["kakao", "kakaotalk", "كاكاو"],
    "qq": ["qq", "tencent qq"],
    "vk": ["vk", "vkontakte"],

    # 🔵 Tech & Mail
    "google": ["google", "gmail", "youtube", "g-", "google voice", "جوجل", "غوغل"],
    "microsoft": ["microsoft", "ms", "outlook", "live.com", "hotmail"],
    "apple": ["apple", "icloud", "itunes", "apple id"],
    "yahoo": ["yahoo", "yahoo code", "ymail"],
    "protonmail": ["proton", "protonmail"],
    
    # 💰 Crypto & Trading
    "binance": ["binance", "bnb", "binances"],
    "coinbase": ["coinbase"],
    "okx": ["okx", "okex"],
    "kucoin": ["kucoin"],
    "bybit": ["bybit"],
    "huobi": ["huobi", "htx"],
    "mexc": ["mexc"],
    "trustwallet": ["trust wallet", "trustwallet"],

    # 💳 Finance & Wallets
    "paytm": ["paytm", "paytm code", "paytm otp"],
    "phonepe": ["phonepe", "phone pe", "phonepe code"],
    "gpay": ["gpay", "google pay", "googlepay"],
    "upi": ["upi", "upi code", "upi otp"],
    "paypal": ["paypal", "pay pal"],
    "cashapp": ["cash app", "cashapp"],
    "wise": ["wise", "transferwise"],

    # 🛒 E-commerce & Delivery
    "amazon": ["amazon", "amzn", "amazon code"],
    "ebay": ["ebay"],
    "aliexpress": ["aliexpress", "ali express"],
    "alibaba": ["alibaba"],
    "daraz": ["daraz", "daraz code"],
    "foodpanda": ["foodpanda", "food panda"],
    "uber": ["uber", "uber code", "uber verification", "uber eats"],
    "pathao": ["pathao", "pathao ride"],

    # 🎮 Gaming & Entertainment
    "netflix": ["netflix", "netflix code"],
    "spotify": ["spotify", "spotify code"],
    "steam": ["steam", "steam guard"],
    "epicgames": ["epic games", "epicgames"],
    "roblox": ["roblox", "roblox code"],
    "riotgames": ["riot", "riot games", "valorant", "league of legends"],
    "garena": ["garena", "free fire", "freefire"],
    "playstation": ["playstation", "psn"],

    # 🎲 Betting & Casino
    "1xbet": ["1xbet", "1x bet"],
    "melbet": ["melbet", "melbet code"],
    "linebet": ["linebet"],
    "bet365": ["bet365"],
    "megapari": ["megapari"],

    # ❤️ Dating
    "tinder": ["tinder", "tinder code"],
    "bumble": ["bumble"],
    "badoo": ["badoo"]
}

def detect_service(text):
    text_lower = str(text).lower()
    for service_key, keywords in SERVICE_SMS_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                return service_key.upper()
    return None

def get_service_info_html(service_text, msg_text=""):
    s = str(service_text).upper().strip()
    m = str(msg_text).lower().strip()
    apps = bot_settings.get("premium_apps", {})
    
    detected_service = s
    if m:
        for service_key, keywords in SERVICE_SMS_KEYWORDS.items():
            for kw in keywords:
                if kw in m:
                    detected_service = service_key.upper()
                    break
            if detected_service != s: break

    clean_s = re.sub(r'[^\w\s]', '', detected_service).strip()
    
    for app_name, data in apps.items():
        if app_name == detected_service or app_name == clean_s or app_name in detected_service or detected_service in app_name:
            full_name = data.get("name", app_name.title())
            char = data.get("char", "📱")
            eid = data.get("id")
            if eid: return full_name, f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
            return full_name, char
            
    if len(detected_service) > 20:
        return "Message", "💬"
        
    return detected_service.title(), "📱"

def get_flag_emoji(iso2):
    """2-letter ISO code থেকে standard flag emoji তৈরি করুন"""
    return iso_to_flag_emoji(iso2)

def _find_dial_code(clean_num):
    """নম্বর থেকে dial code বের করুন। Premium flags আগে, তারপর COUNTRY_DB।"""
    sorted_prem = sorted(bot_settings.get("premium_flags", {}).keys(), key=len, reverse=True)
    for code in sorted_prem:
        if clean_num.startswith(code):
            return code, "premium"
    sorted_db = sorted(COUNTRY_DB.keys(), key=len, reverse=True)
    for code in sorted_db:
        if clean_num.startswith(code):
            return code, "db"
    return "", "none"

def get_country_from_num(num):
    """নম্বর থেকে (flag_html, iso, dial_code) বের করুন"""
    clean = num.replace("+", "").replace(" ", "")
    dial_code, src = _find_dial_code(clean)
    if src == "premium":
        data = bot_settings["premium_flags"][dial_code]
        flag_char = data["char"]
        iso = data.get("iso", "XX")
        eid = data.get("id")
        flag_html = f'<tg-emoji emoji-id="{eid}">{flag_char}</tg-emoji>' if eid else flag_char
        return flag_html, iso, dial_code
    if src == "db":
        info = COUNTRY_DB[dial_code]
        iso = info["iso"]
        flag_char = get_flag_emoji(iso)
        return flag_char, iso, dial_code
    return "🌍", "XX", ""

def mask_smart(num):
    """Country code + xxxxx + last 4 digit স্টাইলে mask করুন। যেমন: 224xxxxx0280"""
    clean = num.replace("+", "").replace(" ", "")
    dial_code, _ = _find_dial_code(clean)
    rest = clean[len(dial_code):]
    if len(rest) > 4:
        middle_len = len(rest) - 4
        last4 = rest[-4:]
        return f"{dial_code}{'x' * middle_len}{last4}"
    return f"{dial_code}{rest}" if dial_code else clean

# ==========================================
# Admin UI: Withdrawal queue (one by one)
# ==========================================
def _wd_status(entry):
    return str((entry or {}).get("status", "pending")).lower()


def _wd_pending_map():
    """req_id -> details of every pending withdrawal (rebuild-safe)."""
    merged_all = {}
    for req_id, data in (local_withdrawals_db or {}).items():
        if not isinstance(data, dict) or _wd_status(data) != "pending":
            continue
        merged = dict(data)
        live = pending_withdrawals.get(req_id) or pending_withdrawals.get(str(req_id)) or {}
        if isinstance(live, dict):
            for key, value in live.items():
                if value not in (None, "", []):
                    merged[key] = value
        merged_all[str(req_id)] = merged
    for req_id, data in (pending_withdrawals or {}).items():
        rid = str(req_id)
        if rid in merged_all or not isinstance(data, dict):
            continue
        merged_all[rid] = dict(data, status="pending")
    return merged_all


def pending_withdrawal_ids():
    items = _wd_pending_map()
    def sort_key(item):
        data = item[1]
        return data.get("created_at") or data.get("timestamp") or 0
    return [rid for rid, _ in sorted(items.items(), key=sort_key)]


def _wd_time_ago(value):
    try:
        seconds = max(0, int(time.time() - float(value or 0)))
    except (TypeError, ValueError):
        return "unknown"
    if seconds < 60:
        return f"{seconds}s ago"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h {(seconds % 3600) // 60}m ago"
    return f"{seconds // 86400}d ago"


def _wd_user_line(req_id, data):
    uid = str(data.get("user_id", ""))
    name = html.escape(str(data.get("full_name") or "User"))
    if uid.isdigit():
        return f"<a href='tg://user?id={uid}'>{name}</a> · <code>{uid}</code>"
    return f"{name} · <code>{html.escape(uid)}</code>"


def wd_stats():
    pending = _wd_pending_map()
    total_amount = sum(float(d.get("amount", 0) or 0) for d in pending.values())
    approved = rejected = approved_amount = 0
    for data in (local_withdrawals_db or {}).values():
        if not isinstance(data, dict):
            continue
        status = _wd_status(data)
        if status == "approved":
            approved += 1
            approved_amount += float(data.get("amount", 0) or 0)
        elif status == "rejected":
            rejected += 1
    return {
        "pending": len(pending),
        "pending_amount": round(total_amount, 2),
        "approved": approved,
        "approved_amount": round(approved_amount, 2),
        "rejected": rejected,
    }


def wd_menu_text(notice=""):
    stats = wd_stats()
    lines = []
    if notice:
        lines.extend([notice, ""])
    lines.append(f"{PEM['money']} <b>WITHDRAWAL CONTROL</b>")
    lines.append("\u2501" * 16)
    lines.append(f"⏳ Pending: <b>{stats['pending']}</b> · 💰 {stats['pending_amount']} ৳")
    lines.append(f"✅ Paid: <b>{stats['approved']}</b> · 💰 {stats['approved_amount']} ৳")
    lines.append(f"❌ Rejected: <b>{stats['rejected']}</b>")
    lines.append("")
    if stats["pending"]:
        lines.append("<i>Tap ⏳ Pending to review them one by one. Pay / Reject moves to the next request automatically.</i>")
    else:
        lines.append("<i>No pending withdrawal right now ✅</i>")
    return render_body_text("\n".join(lines))


def wd_menu_keyboard():
    stats = wd_stats()
    return {"inline_keyboard": [
        [{"text": f"⏳ Pending ({stats['pending']})", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "wd_pending", "style": "success" if stats["pending"] else "primary"}],
        [{"text": "✅ Paid list", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "wd_hist_a", "style": "success"},
         {"text": "❌ Rejected list", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "wd_hist_r", "style": "danger"}],
        [{"text": "🔄 Refresh", "icon_custom_emoji_id": "5192812028632274956", "callback_data": "wd_menu", "style": "primary"},
         {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}],
    ]}


def wd_card_text(req_id, notice=""):
    pending = _wd_pending_map()
    data = pending.get(str(req_id))
    if not data:
        return render_body_text(
            f"{PEM['no']} <b>This request is no longer pending.</b>\n\n"
            "It was already paid or rejected. Tap ⏭ Next to see the current queue."
        )
    ids = list(pending.keys())
    try:
        index = ids.index(str(req_id)) + 1
    except ValueError:
        index = 1
    uid = str(data.get("user_id", ""))
    user_balance = bot_settings.get("__noop", 0)
    try:
        user_balance = _get_local_user(uid).get("balance", 0.0) if uid.isdigit() else 0
    except Exception:
        user_balance = 0
    total_otps = data.get("total_otps")
    if total_otps is None:
        try:
            total_otps = _get_local_user(uid).get("total_otps", 0) if uid.isdigit() else 0
        except Exception:
            total_otps = 0
    lines = []
    if notice:
        lines.extend([notice, ""])
    lines += [
        f"{PEM['money']} <b>WITHDRAWAL REQUEST</b> · <b>{index}/{len(ids)}</b>",
        "\u2501" * 16,
        f"👤 <b>User:</b> {_wd_user_line(req_id, data)}",
        f"💳 <b>Amount:</b> <b>{data.get('amount', 0)}</b> ৳",
        f"🏦 <b>Method:</b> {html.escape(str(data.get('method', '-')))}",
        f"📱 <b>Number:</b> <code>{html.escape(str(data.get('number', '-')))}</code>",
        "\u2501" * 16,
        f"🔐 <b>OTP received:</b> {total_otps}",
        f"💰 <b>User balance:</b> {user_balance} ৳",
        f"🧾 <b>Req ID:</b> <code>{html.escape(str(req_id))}</code>",
        f"🕒 <b>Requested:</b> {_wd_time_ago(data.get('created_at') or data.get('timestamp'))}",
        "\u2501" * 16,
        "⏳ <b>Status:</b> PENDING",
    ]
    return render_body_text("\n".join(lines))


def wd_card_keyboard(req_id):
    ids = pending_withdrawal_ids()
    total = len(ids)
    rows = [
        [{"text": "✅ PAY", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"wdq_pay_{req_id}", "style": "success"},
         {"text": "❌ Reject", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"wdq_rej_{req_id}", "style": "danger"}],
    ]
    nav = []
    if total > 1:
        nav.append({"text": "⏭ Next", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"wdq_next_{req_id}", "style": "primary"})
    nav.append({"text": "🔄 Refresh", "icon_custom_emoji_id": "5192812028632274956", "callback_data": f"wdq_show_{req_id}", "style": "primary"})
    rows.append(nav)
    rows.append([
        {"text": f"⏳ Pending ({total})", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "wd_menu", "style": "success"},
        {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wd_menu", "style": "danger"},
    ])
    return {"inline_keyboard": rows}


def wd_next_pending_id(after_req_id):
    ids = pending_withdrawal_ids()
    if not ids:
        return None
    if after_req_id in ids:
        pos = ids.index(after_req_id) + 1
        return ids[pos % len(ids)] if len(ids) > 1 else ids[0]
    return ids[0]


def process_withdrawal_action(req_id, action, admin_id=None):
    """Approve or reject one withdrawal. Returns (ok, message, next_req_id)."""
    action = str(action or "").upper()
    pending = _wd_pending_map()
    data = pending.get(str(req_id))
    is_approve = action in ("PAY", "APPROVE", "WAPP")
    if not data:
        return False, "❌ Request already processed or not found.", (pending_withdrawal_ids() or [None])[0]
    uid = data.get("user_id")
    amount = float(data.get("amount", 0) or 0)
    number = str(data.get("number", ""))
    full_name = data.get("full_name") or uid
    try:
        uid_int = int(uid)
    except (TypeError, ValueError):
        uid_int = None

    status = "approved" if is_approve else "rejected"
    _update_local_withdrawal(req_id, {
        "status": status,
        "processed_by": str(admin_id or ""),
        "processed_at": time.time(),
    })
    if req_id in pending_withdrawals:
        live = pending_withdrawals[req_id]
        for sm in live.get("sent_messages", []) or []:
            try:
                masked_num = mask_number(number, user_id=uid_int) if is_approve else number
                status_text = "APPROVED" if is_approve else "REJECTED"
                note = f"🎙 <b>WITHDRAWAL {status_text}</b>\n\n👤 <b>USER:</b> {html.escape(str(full_name))}\n💳 <b>WITHDRAWAL:</b> {amount} BDT\n🍏 <b>NUMBER:</b> <code>{html.escape(str(masked_num))}</code>\n🏦 <b>METHOD:</b> {html.escape(str(data.get('method', '-')))}\n\n🧾 <b>REQ ID:</b> {html.escape(str(req_id))}\n👨‍⚖️ <b>PROCESSED BY ADMIN</b>"
                edit_message(sm.get("chat_id"), sm.get("message_id"), render_body_text(note))
            except Exception:
                pass
        del pending_withdrawals[req_id]

    if is_approve:
        if uid_int:
            try:
                send_message(uid_int, render_body_text(f"{PEM['ok']} Your {amount:g} ৳ withdrawal request has been paid successfully!"))
            except Exception:
                pass
        result = f"✅ <b>PAID</b> · {amount:g} ৳ → {html.escape(str(full_name))}"
    else:
        if uid_int:
            try:
                update_balance(uid_int, amount)
                send_message(uid_int, render_body_text(f"{PEM['no']} Your {amount:g} ৳ withdrawal request was rejected. Balance refunded."))
            except Exception:
                pass
        result = f"❌ <b>REJECTED & REFUNDED</b> · {amount:g} ৳ → {html.escape(str(full_name))}"
    return True, result, wd_next_pending_id(req_id)


def wd_history_text(status="approved", limit=10):
    entries = []
    for req_id, data in (local_withdrawals_db or {}).items():
        if not isinstance(data, dict) or _wd_status(data) != status:
            continue
        entries.append((req_id, data))
    entries.sort(key=lambda item: item[1].get("processed_at") or item[1].get("created_at") or item[1].get("timestamp") or 0, reverse=True)
    entries = entries[:limit]
    title = "PAID WITHDRAWALS" if status == "approved" else "REJECTED WITHDRAWALS"
    icon = "✅" if status == "approved" else "❌"
    lines = [f"{PEM['money']} <b>{title}</b>", "\u2501" * 16]
    if not entries:
        lines.append("<i>Nothing here yet.</i>")
    for req_id, data in entries:
        lines.append(
            f"{icon} <b>{data.get('amount', 0)} ৳</b> · {html.escape(str(data.get('method', '-')))} · "
            f"<code>{html.escape(str(data.get('user_id', '-')))}</code> · {_wd_time_ago(data.get('processed_at') or data.get('created_at'))}"
        )
        lines.append(f"   🧾 <code>{html.escape(str(req_id))}</code> 📱 <code>{html.escape(str(data.get('number', '-')))}</code>")
    return render_body_text("\n".join(lines))


def wd_history_keyboard():
    return {"inline_keyboard": [
        [{"text": "⏳ Pending", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "wd_pending", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wd_menu", "style": "danger"}],
    ]}


def rebuild_pending_withdrawals():
    """After a restart, rehydrate the in-memory pending queue from the JSON DB."""
    restored = 0
    for req_id, data in (local_withdrawals_db or {}).items():
        if not isinstance(data, dict) or _wd_status(data) != "pending":
            continue
        if req_id not in pending_withdrawals:
            pending_withdrawals[req_id] = {
                "user_id": int(data["user_id"]) if str(data.get("user_id", "")).isdigit() else data.get("user_id"),
                "amount": float(data.get("amount", 0) or 0),
                "method": data.get("method", ""),
                "number": data.get("number", ""),
                "full_name": data.get("full_name", ""),
                "sent_messages": [],
            }
            restored += 1
    if restored:
        print(f"♻️ Restored {restored} pending withdrawal(s) from disk")
    return restored


# ==========================================
# OTP / SMS Message Styles
# ==========================================
# {flag} {iso} {app} {number} {full_number} {otp} {lang} {dial} {country} {time} {date}
OTP_STYLE_LIBRARY = [
    {
        "id": "border",
        "name": "Border Line (default)",
        "mask": True,
        "template": "━━━━━━━━━━━━━━━━━━\n{flag} {iso} {app} {number} {lang}\n━━━━━━━━━━━━━━━━━━",
    },
    {
        "id": "box",
        "name": "Box",
        "mask": True,
        "template": "╔══════════════════╗\n   {flag} {iso} {app}\n   📱 {number}\n   🔑 {otp}\n╚══════════════════╝",
    },
    {
        "id": "round_box",
        "name": "Round Box",
        "mask": True,
        "template": "╭━━━━━━━━━━━━━━━╮\n┃ {flag} {iso} {app}\n┃ 📱 {number}\n┃ 🔐 {otp}\n╰━━━━━━━━━━━━━━━╯",
    },
    {
        "id": "card",
        "name": "Clean Card",
        "mask": True,
        "template": "┌──────────────────┐\n│ {app} · {iso} {flag}\n│ 📱 <code>{number}</code>\n│ 🔑 <code>{otp}</code>\n└──────────────────┘",
    },
    {
        "id": "otp_first",
        "name": "OTP First (big code)",
        "mask": True,
        "template": "🔐 <b>{otp}</b>\n{flag} {iso} {app}\n📱 {number} {lang}",
    },
    {
        "id": "minimal",
        "name": "Minimal",
        "mask": True,
        "template": "{flag} {iso} {app} | {number} | {otp} {lang}",
    },
    {
        "id": "lines",
        "name": "Label Lines",
        "mask": False,
        "template": "{flag} <b>Country</b>: {country} ({dial})\n📲 <b>Service</b>: {app}\n☎️ <b>Number</b>: <code>{full_number}</code>\n🔑 <b>OTP</b>: <b>{otp}</b>\n🌐 <b>Lang</b>: {lang}",
    },
    {
        "id": "arrow",
        "name": "Arrow",
        "mask": True,
        "template": "➜ {flag} {iso} {app}\n➜ 📱 {number}\n➜ 🔑 {otp}",
    },
]

OTP_STYLE_PLACEHOLDERS = (
    "{flag} {iso} {app} {number} {full_number} {otp} {lang} "
    "{dial} {country} {time} {date} {sms}"
)


def get_custom_otp_styles():
    styles = bot_settings.get("otp_styles")
    if not isinstance(styles, list):
        styles = []
        bot_settings["otp_styles"] = styles
    return [s for s in styles if isinstance(s, dict) and s.get("id") and s.get("template")]


def all_otp_styles():
    styles = [dict(s) for s in OTP_STYLE_LIBRARY]
    styles.extend(dict(s) for s in get_custom_otp_styles() if s.get("id") not in {b["id"] for b in OTP_STYLE_LIBRARY})
    return styles


RANDOM_OTP_STYLE_ID = "all"
RANDOM_OTP_STYLE_LABEL = "🎲 All / Random (mix)"

_style_rotation_lock = threading.Lock()
_style_rotation_state = {}  # scope -> {"pool": [ids...], "last": style_id}


def get_otp_style(style_id):
    if str(style_id) == RANDOM_OTP_STYLE_ID:
        return {"id": RANDOM_OTP_STYLE_ID, "name": RANDOM_OTP_STYLE_LABEL,
                "template": OTP_STYLE_LIBRARY[0]["template"], "mask": True}
    for style in all_otp_styles():
        if style.get("id") == style_id:
            return style
    return OTP_STYLE_LIBRARY[0]


def _all_style_ids():
    return [str(s["id"]) for s in all_otp_styles() if str(s.get("id")) != RANDOM_OTP_STYLE_ID]


def next_random_otp_style(scope="group"):
    """🎲 Pick the next style from a shuffled bag.

    One bag = every style exactly once in random order, so consecutive SMS never
    repeat a style until all of them have been used.
    """
    style_ids = _all_style_ids()
    if not style_ids:
        return OTP_STYLE_LIBRARY[0]
    scope = scope or "group"
    with _style_rotation_lock:
        state = _style_rotation_state.setdefault(scope, {"pool": [], "last": None})
        pool = [sid for sid in (state.get("pool") or []) if sid in style_ids]
        if not pool:
            pool = list(style_ids)
            random.shuffle(pool)
            last = state.get("last")
            if len(pool) > 1 and last and pool[0] == last:
                swap_at = random.randrange(1, len(pool))
                pool[0], pool[swap_at] = pool[swap_at], pool[0]
        picked = pool.pop(0)
        state["pool"] = pool
        state["last"] = picked
    return get_otp_style(picked)


def reset_random_style_history(scope=None):
    with _style_rotation_lock:
        if scope:
            _style_rotation_state.pop(scope, None)
        else:
            _style_rotation_state.clear()


def active_otp_style_id(for_group=True):
    key = "otp_style_group" if for_group else "otp_style_user"
    style_id = str(bot_settings.get(key) or "border")
    if style_id != RANDOM_OTP_STYLE_ID and style_id not in {s["id"] for s in all_otp_styles()}:
        style_id = "border"
    return style_id


def resolve_otp_style(style_id=None, for_group=True, scope=None):
    """Real style for one delivery — resolves the 🎲 All (random) mode."""
    scope = scope or ("group" if for_group else "user")
    if style_id not in (None, ""):
        style_id = str(style_id)
        if style_id == RANDOM_OTP_STYLE_ID:
            return next_random_otp_style(scope)
        return get_otp_style(style_id)
    if active_otp_style_id(for_group=for_group) == RANDOM_OTP_STYLE_ID:
        return next_random_otp_style(scope)
    return get_otp_style(active_otp_style_id(for_group=for_group))






def otp_style_context(num, app_full_name, lang, masked, prem_html, otp="", sms=""):
    flag_html, iso, dial_code = get_country_from_num(num)
    clean_number = str(num).replace("+", "").replace(" ", "").strip()
    app_display = app_full_name
    if bot_settings.get("premium_emoji_on") and prem_html:
        app_display = prem_html
    country_name = iso
    for _code, info in list(bot_settings.get("premium_flags", {}).items()) + list(COUNTRY_DB.items()):
        if isinstance(info, dict) and str(info.get("iso", "")).upper() == str(iso).upper():
            country_name = info.get("name") or iso
            break
    sms_text = str(sms or "").strip()
    if len(sms_text) > 1200:
        sms_text = sms_text[:1200] + "…"
    now = datetime.now()
    return {
        "sms": html.escape(sms_text),
        "flag": flag_html,
        "iso": iso,
        "app": app_display,
        "app_plain": app_full_name,
        "number": mask_smart(num) if masked else clean_number,
        "full_number": clean_number,
        "otp": str(otp or ""),
        "lang": lang,
        "dial": dial_code or "",
        "country": country_name,
        "time": now.strftime("%H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
    }


def render_otp_style(style, context, fallback_mask=True):
    template = str((style or {}).get("template") or "").strip()
    if not template:
        template = OTP_STYLE_LIBRARY[0]["template"]
    masked = bool(fallback_mask and (style or {}).get("mask", True))
    ctx = dict(context)
    if not masked:
        ctx["number"] = ctx.get("full_number", ctx.get("number", ""))
    text = template
    for key, value in ctx.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def build_otp_message(num, app_full_name, lang, masked=True, prem_html=None, otp="",
                      style_id=None, for_group=False, sms=""):
    style = resolve_otp_style(style_id, for_group=for_group)
    display_otp = str(otp or "")
    sms_text = str(sms or "").strip()
    if for_group:
        # The group only gets a placeholder; the real code goes to the user inbox.
        display_otp = "not your code"
        real_otp = str(otp or "").strip()
        if real_otp:
            for variant in {real_otp, real_otp.replace("-", ""), real_otp.replace(" ", "")}:
                if variant:
                    sms_text = sms_text.replace(variant, "******")
    context = otp_style_context(num, app_full_name, lang, masked, prem_html, display_otp, sms=sms_text)
    text = render_otp_style(style, context, fallback_mask=masked)
    if len(sms_text) > 1200:
        sms_text = sms_text[:1200] + "…"
    # Custom styles may place {sms} anywhere; default styles get a clean block.
    if sms_text and "{sms}" not in str((style or {}).get("template") or ""):
        text += f"\n\n💬 <b>Full SMS:</b>\n{html.escape(sms_text)}"
    return text


def format_otp_display(num, app_full_name, lang, masked=True, prem_html=None, otp="",
                       style_id=None, for_group=False, sms=""):
    """Render the OTP message using the admin selected style."""
    return build_otp_message(num, app_full_name, lang, masked=masked, prem_html=prem_html,
                             otp=otp, style_id=style_id, for_group=for_group, sms=sms)


def detect_language(text):
    if not text: return "#EN"
    text_str = str(text)

    # 1. Accurate alphabet detection using Unicode Block (100% Accurate for scripts)
    if any('\u0600' <= c <= '\u06ff' for c in text_str): return "#AR" # Arabic / Persian / Urdu
    if any('\u0980' <= c <= '\u09ff' for c in text_str): return "#BN" # Bengali
    if any('\u0900' <= c <= '\u097f' for c in text_str): return "#HI" # Hindi / Marathi / Nepali
    if any('\u0a00' <= c <= '\u0a7f' for c in text_str): return "#PA" # Punjabi (Gurmukhi)
    if any('\u0a80' <= c <= '\u0aff' for c in text_str): return "#GU" # Gujarati
    if any('\u0b00' <= c <= '\u0b7f' for c in text_str): return "#OR" # Odia
    if any('\u0b80' <= c <= '\u0bff' for c in text_str): return "#TA" # Tamil
    if any('\u0c00' <= c <= '\u0c7f' for c in text_str): return "#TE" # Telugu
    if any('\u0c80' <= c <= '\u0cff' for c in text_str): return "#KN" # Kannada
    if any('\u0d00' <= c <= '\u0d7f' for c in text_str): return "#ML" # Malayalam
    if any('\u0d80' <= c <= '\u0dff' for c in text_str): return "#SI" # Sinhala
    if any('\u0e00' <= c <= '\u0e7f' for c in text_str): return "#TH" # Thai
    if any('\u0e80' <= c <= '\u0eff' for c in text_str): return "#LO" # Lao
    if any('\u0f00' <= c <= '\u0fff' for c in text_str): return "#BO" # Tibetan
    if any('\u1000' <= c <= '\u109f' for c in text_str): return "#MY" # Burmese (Myanmar)
    if any('\u1200' <= c <= '\u137f' for c in text_str): return "#AM" # Amharic (Ethiopic)
    if any('\u1780' <= c <= '\u17ff' for c in text_str): return "#KM" # Khmer
    if any('\u10a0' <= c <= '\u10ff' for c in text_str): return "#KA" # Georgian
    if any('\u0530' <= c <= '\u058f' for c in text_str): return "#HY" # Armenian
    if any('\u0590' <= c <= '\u05ff' for c in text_str): return "#HE" # Hebrew
    if any('\u0370' <= c <= '\u03ff' for c in text_str): return "#EL" # Greek
    if any('\u0400' <= c <= '\u04ff' for c in text_str): return "#RU" # Russian / Ukrainian (Cyrillic)
    if any('\u4e00' <= c <= '\u9fff' for c in text_str): return "#ZH" # Chinese
    if any('\u3040' <= c <= '\u309f' or '\u30a0' <= c <= '\u30ff' for c in text_str): return "#JA" # Japanese
    if any('\uac00' <= c <= '\ud7af' for c in text_str): return "#KO" # Korean

    # 2. Language detection using OTP Keywords (Latin script languages)
    text_lower = text_str.lower()
    
    # Asian / Pacific
    if any(w in text_lower for w in ["kode verifikasi", "jangan bagikan", "rahasia"]): return "#ID" # Indonesian
    if any(w in text_lower for w in ["kod pengesahan", "jangan kongsi"]): return "#MS" # Malay
    if any(w in text_lower for w in ["mã của bạn", "không chia sẻ", "mã xác minh"]): return "#VN" # Vietnamese
    if any(w in text_lower for w in ["ang iyong code", "huwag ibahagi"]): return "#TL" # Tagalog / Filipino
    
    # European / Americas
    if any(w in text_lower for w in ["código", "tu código", "verificación", "no compartas"]): return "#ES" # Spanish
    if any(w in text_lower for w in ["seu código", "código de verificação", "não compartilhe"]): return "#PT" # Portuguese
    if any(w in text_lower for w in ["code secret", "ne partagez pas", "votre code"]): return "#FR" # French
    if any(w in text_lower for w in ["dein code", "bestätigungscode", "nicht teilen"]): return "#DE" # German
    if any(w in text_lower for w in ["il tuo codice", "codice di verifica", "non condividere"]): return "#IT" # Italian
    if any(w in text_lower for w in ["twój kod", "nie udostępniaj", "kod weryfikacyjny"]): return "#PL" # Polish
    if any(w in text_lower for w in ["doğrulama kodu", "paylaşmayın", "onay kodu"]): return "#TR" # Turkish
    if any(w in text_lower for w in ["jouw code", "verificatiecode", "niet delen"]): return "#NL" # Dutch
    if any(w in text_lower for w in ["din kod", "verifieringskod", "dela inte"]): return "#SV" # Swedish
    if any(w in text_lower for w in ["bekræftelseskode", "del ikke"]): return "#DA" # Danish
    if any(w in text_lower for w in ["bekreftelseskode", "ikke del"]): return "#NO" # Norwegian
    if any(w in text_lower for w in ["vahvistuskoodi", "älä jaa"]): return "#FI" # Finnish
    if any(w in text_lower for w in ["váš kód", "ověřovací kód", "nesdílejte"]): return "#CS" # Czech
    if any(w in text_lower for w in ["overovací kód", "nezdieľajte"]): return "#SK" # Slovak
    if any(w in text_lower for w in ["ellenőrző kód", "ne oszd meg"]): return "#HU" # Hungarian
    if any(w in text_lower for w in ["codul tău", "codul de verificare", "nu partaja"]): return "#RO" # Romanian
    if any(w in text_lower for w in ["kontrolni kod", "kod za potvrdu", "ne delite"]): return "#HR" # Croatian/Serbian
    if any(w in text_lower for w in ["код за потвърждение", "не споделяйте"]): return "#BG" # Bulgarian
    if any(w in text_lower for w in ["ваш код", "код підтвердження"]): return "#UK" # Ukrainian
    
    # African
    if any(w in text_lower for w in ["msimbo wako", "usishiriki"]): return "#SW" # Swahili
    if any(w in text_lower for w in ["verifikasiekode", "moenie deel nie"]): return "#AF" # Afrikaans
    
    # 3. Default if none of the above matches
    return "#EN"

def parse_chat_id(text):
    text = text.strip()
    if text.startswith("-100") or (text.startswith("-") and text[1:].isdigit()):
        return text
    if "t.me/" in text:
        parts = text.split("/")
        username = parts[-1]
        if username: return "@" + username if not username.startswith("@") else username
    if text.startswith("@"):
        return text
    return "@" + text

def is_admin(user_id):
    return user_id in bot_settings["admins"] or user_id == OWNER_ID

def _get_fj_chat_id(entry):
    if isinstance(entry, dict):
        return entry.get("chat_id", "")
    return entry

def _get_fj_info(entry):
    if isinstance(entry, dict):
        return entry
    return {"chat_id": entry, "type": "channel", "title": str(entry), "invite_link": "", "is_private": False}

def auto_detect_chat(chat_id_raw):
    res = api_call("getChat", {"chat_id": chat_id_raw})
    if not res.get("ok"):
        return None
    chat = res["result"]
    chat_type = chat.get("type", "")
    title = chat.get("title", str(chat_id_raw))
    username = chat.get("username", "")
    is_private = not bool(username)
    if chat_type in ["supergroup", "group"]:
        detected_type = "group"
    else:
        detected_type = "channel"
    invite_link = ""
    if is_private:
        link_res = api_call("exportChatInviteLink", {"chat_id": chat_id_raw})
        if link_res.get("ok"):
            invite_link = link_res["result"]
    else:
        invite_link = f"https://t.me/{username}"
    return {
        "chat_id": str(chat.get("id", chat_id_raw)),
        "type": detected_type,
        "title": title,
        "invite_link": invite_link,
        "is_private": is_private
    }

def check_force_join(user_id):
    if not bot_settings["fj_on"] or not bot_settings["fj_channels"]: return True
    if is_admin(user_id): return True
    for entry in bot_settings["fj_channels"]:
        ch = _get_fj_chat_id(entry)
        res = api_call("getChatMember", {"chat_id": ch, "user_id": user_id})
        if not res.get("ok"):
            # API error হলে (bot not admin বা অন্য কারণ) — skip করুন, block করবেন না
            continue
        status = res["result"].get("status", "left")
        if status in ["left", "kicked"]:
            return False
    return True

def send_force_join_msg(chat_id):
    kb = []
    for entry in bot_settings["fj_channels"]:
        info = _get_fj_info(entry)
        ch_type = info.get("type", "channel")
        title = info.get("title", "")
        invite_link = info.get("invite_link", "")
        ch_id = info.get("chat_id", "")
        if invite_link:
            url = invite_link
        elif str(ch_id).startswith("@"):
            url = f"https://t.me/{ch_id.replace('@', '')}"
        else:
            url = f"https://t.me/{ch_id}"
        type_label = "Channel" if ch_type == "channel" else "Group"
        btn_text = f"Join {type_label}: {title}" if title else f"Join {type_label}"
        kb.append([{"text": btn_text, "icon_custom_emoji_id": "5789428375261023681", "url": url, "style": "primary"}])
    kb.append([{"text": "Check Joined", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "check_fj", "style": "success"}])
    send_message(chat_id, render_body_text(f"{PEM['warn']} <b>Please join our channels/groups to use the bot!</b>"), reply_markup={"inline_keyboard": kb})

def is_user_banned(user_id):
    if is_admin(user_id): return False
    if user_id in user_banned_cache and time.time() - user_banned_cache[user_id]['time'] < 60:
        return user_banned_cache[user_id]['banned']
    local_u = _get_local_user(user_id)
    banned = local_u.get("banned", False)
    user_banned_cache[user_id] = {'banned': banned, 'time': time.time()}
    return banned

# ==========================================
# OTP Code Extraction
# ==========================================
def extract_otp_code(text):
    clean_text = re.sub(r'[\u200B-\u200D\uFEFF]', '', str(text))

    # 1. Multi-part OTPs (e.g. 123-456 or 809-761)
    multi_part = re.search(r'(\d{3}[-\s]+\d{3})|(\d{2}[-\s]+\d{2}[-\s]+\d{2})', clean_text)
    if multi_part:
        # Keep hyphen (-) if present, but remove spaces and join together
        return multi_part.group(0).replace(" ", "")

    # 2. Keyword-based extraction
    otp_keywords = ['code', 'is', 'otp', 'pin', 'verification', 'auth', 'رمز', 'your code']
    keywords_pattern = '|'.join(otp_keywords)
    keyword_match = re.search(rf'(?:{keywords_pattern})\s*(?:is|:|-|=)?\s*([a-z0-9]{{4,10}})', clean_text, re.I)
    if keyword_match and keyword_match.group(1).isdigit():
        return keyword_match.group(1)
        
    keyword_match_rev = re.search(rf'([a-z0-9]{{4,10}})\s*(?:is your|is the|code)', clean_text, re.I)
    if keyword_match_rev and keyword_match_rev.group(1).isdigit():
        return keyword_match_rev.group(1)

    # 3. Google OTP
    g_match = re.search(r'G-(\d{6})', clean_text, re.IGNORECASE)
    if g_match: return g_match.group(1)

    # 4. Digit sequences fallback
    digit_matches = re.findall(r'(?<!\d)\d{4,8}(?!\d)', clean_text)
    if digit_matches: return digit_matches[0]

    return None

def panel_monitor_thread():
    global processed_otps, recent_traffic, panel_warmup_done
    first_run = True
    while True:
        try:
            _auto_sync_panel_services()
            for idx, p in enumerate(bot_settings.get("panels", [])):
                if p.get("status") == "ON":
                    stats = _otp_stats_for(p.get("name"))
                    stats["polls"] = int(stats.get("polls", 0)) + 1
                    
                    if is_number_api_panel(p):
                        # 🌟 MRSXSMS SMS API Panel Monitoring
                        parsed_data = []
                        base_url = p.get("base_url", "").strip()
                        api_key = p.get("api_key", "").strip()
                        if not base_url or not api_key:
                            continue
                        getmsg_url = get_number_panel_url(p, "getmsg_url")
                        headers_vx = get_number_panel_headers(p)
                        try:
                            otp_res = requests.get(getmsg_url, headers=headers_vx, timeout=15)
                            if otp_res.status_code != 200:
                                stats["errors"] = int(stats.get("errors", 0)) + 1
                                stats["last_error"] = f"HTTP {otp_res.status_code}"
                                stats["last_note"] = f"getmsg HTTP {otp_res.status_code}"
                                continue
                            try:
                                otp_data = otp_res.json()
                            except Exception:
                                stats["errors"] = int(stats.get("errors", 0)) + 1
                                stats["last_error"] = "getmsg returned non-JSON"
                                stats["last_note"] = "getmsg non-JSON response"
                                continue
                            items = extract_number_panel_otps(otp_data)
                            if "lastSeenGetnumIds" not in p or not isinstance(p["lastSeenGetnumIds"], list):
                                p["lastSeenGetnumIds"] = []
                            is_initial = len(p["lastSeenGetnumIds"]) == 0
                            updated = False
                            for item in items:
                                unique_key = item["unique"]
                                if unique_key and (item["message"] or item["otp"]) and unique_key not in p["lastSeenGetnumIds"]:
                                    p["lastSeenGetnumIds"].append(unique_key)
                                    updated = True
                                    if not is_initial:
                                        parsed_data.append({
                                            "number": item["number"],
                                            "otp": item["otp"],
                                            "message": item["message"],
                                        })
                            if len(p["lastSeenGetnumIds"]) > 500:
                                p["lastSeenGetnumIds"] = p["lastSeenGetnumIds"][-500:]
                            if updated:
                                save_db()
                            stats["last_note"] = f"getmsg OK · rows={len(items)} · new={len(parsed_data)}"
                            if not parsed_data:
                                continue
                        except Exception as e:
                            stats["errors"] = int(stats.get("errors", 0)) + 1
                            stats["last_error"] = str(e)[:120]
                            stats["last_note"] = f"error: {str(e)[:60]}"
                            continue

                    else:
                        continue
                    
                    stats = _otp_stats_for(p.get("name"))
                    stats["last_poll"] = time.time()
                    stats["fetched"] = int(stats.get("fetched", 0)) + len(parsed_data or [])

                    # Per-panel warmup: naye panel ke purane OTPs skip karo
                    panel_needs_warmup = p.get("needs_warmup", False)
                    for item in parsed_data:
                        num = item["number"]
                        otp = item["otp"]
                        msg_text = item["message"]
                        unique_id = f"{num}_{otp}"
                        
                        if unique_id not in processed_otps:
                            _track_processed_otp(unique_id)
                            
                            # Warmup: first run ya naye panel ke purane OTPs skip karo
                            if first_run or panel_needs_warmup:
                                continue
                                 
                            char, iso = get_flag_and_code(num)
                            app_full_name, prem_app_html = get_service_info_html(p.get("name", "Panel"), msg_text)
                            current_time = time.time()
                            
                            recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                            recent_traffic.append({
                                "service": app_full_name,
                                "iso": iso,
                                "flag": char,
                                "number": num,
                                "time": current_time
                            })
                            # Save to local file
                            save_local_db()
                                 
                            display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                            lang = detect_language(msg_text)
                            
                            owners = find_otp_owners(num)
                            
                            first_owner = owners[0] if owners else None
                            masked = mask_number(display_num, user_id=first_owner)
                            
                            group_ok = send_otp_to_groups(
                                num, otp, app_full_name, lang, prem_app_html,
                                display_num, panel_name=p.get("name", "Panel"), sms=msg_text)

                            user_ok = 0
                            for owner_id in owners:
                                inbox_msg = render_body_text(format_otp_display(
                                    display_num, app_full_name, lang, masked=False,
                                    prem_html=prem_app_html, otp=otp, for_group=False, sms=msg_text))
                                inbox_kb = [[{"text": f"{otp}", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]]

                                # Reward addition logic
                                reward = float(bot_settings.get("otp_reward", 0.0))
                                if reward > 0:
                                    update_balance(owner_id, reward)
                                    inbox_kb.append([{"text": f"Added {reward} ৳", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "ignore", "style": "primary"}])

                                sent = send_message(owner_id, inbox_msg, reply_markup={"inline_keyboard": inbox_kb})
                                if sent.get("ok"):
                                    user_ok += 1
                                else:
                                    print(f"❌ OTP send failed for user {owner_id}: {sent.get('description', 'Unknown error')}")
                                _increment_local_user(owner_id, "total_otps", 1)

                            stats = _otp_stats_for(p.get("name"))
                            stats["user"] = int(stats.get("user", 0)) + user_ok
                            stats["group"] = int(stats.get("group", 0)) + group_ok
                            if not owners:
                                stats["unmatched"] = int(stats.get("unmatched", 0)) + 1
                            _otp_log_event(p.get("name"), num, otp, owners, group_ok, bool(owners))
                            try:
                                clean_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                _track_otp_received(clean_num)
                            except: pass

            # Console feed: every new console SMS also goes to the OTP groups.
            for console_panel in bot_settings.get("panels", []):
                if not isinstance(console_panel, dict):
                    continue
                if console_panel.get("type") != MRSXSMS_PANEL_TYPE or console_panel.get("status") != "ON":
                    continue
                try:
                    poll_mrsxsms_console_feed(console_panel)
                except Exception as console_exc:
                    print(f"⚠️ Console feed error [{console_panel.get('name', 'Panel')}]: {str(console_exc)[:80]}")
        except Exception as e:
            print(f"⚠️ Panel monitor error: {str(e)[:80]}")
        if first_run:
            first_run = False
            panel_warmup_done = True
            print("🧹 Panel warmup done — old OTPs skipped, now processing new ones only.")
        # Per-panel warmup complete — flag hatao
        for p in bot_settings.get("panels", []):
            if p.get("needs_warmup"):
                p["needs_warmup"] = False
                save_db()
                print(f"🧹 Panel '{p.get('name')}' warmup done — old OTPs skipped.")
        time.sleep(5) 

# ==========================================
# User Management
# ==========================================
# 🌟 Local User Cache
user_cache = {}

def get_user(user_id):
    if user_id in user_cache: return user_cache[user_id]
    data = _get_local_user(user_id)
    user_cache[user_id] = data
    return data

def update_balance(user_id, amount):
    _increment_local_user(user_id, "balance", float(amount))

def add_referral(inviter_id, new_user_id):
    u_data = _get_local_user(new_user_id)
    if not u_data.get("ref_paid"):
        _update_local_user(new_user_id, {"referred_by": inviter_id, "ref_paid": True})
        reward = bot_settings.get("refer_reward", 0.2)
        update_balance(inviter_id, reward)
        _increment_local_user(inviter_id, "total_refers", 1)
        
        ref_msg = (
            f"{PEM['gift']} <b>New Referral !</b>\n"
            f"------------------\n"
            f"\U0001f525 <b>You Received {reward} BDT</b>\n"
            f"------------------\n"
            f"{PEM['user']} <b>From User ID:</b> <code>{new_user_id}</code>"
        )
        send_message(inviter_id, render_body_text(ref_msg))

# ==========================================
# UI Keyboards & Menu Builders
# ==========================================
def get_cancel_kb():
    return {"inline_keyboard": [[sys_button("cancel", callback_data="cancel_state")]]}

def get_menu_buttons():
    """Fixed main keyboard buttons (menu editor removed)."""
    return deepcopy(DEFAULT_MENU_BUTTONS)


def get_menu_per_row():
    return 2


def menu_action_of_button(button):
    action = str((button or {}).get("action", "")).strip()
    return action if action in MENU_ACTION_LABELS else ""


def menu_button_label(button):
    action = menu_action_of_button(button)
    label = str((button or {}).get("label") or MENU_ACTION_LABELS.get(action, "Button")).strip()
    return label[:64] or MENU_ACTION_LABELS.get(action, "Button")


def _render_menu_button(button):
    action = menu_action_of_button(button)
    if not action:
        return None
    item = {"text": menu_button_label(button), "style": button.get("style", "primary")}
    if button.get("emoji"):
        item["icon_custom_emoji_id"] = str(button["emoji"])
    return item


def main_menu(user_id):
    """Reply keyboard built from the fixed default menu buttons."""
    per_row = get_menu_per_row()
    kb, current, used_actions = [], [], set()
    for button in get_menu_buttons():
        if not isinstance(button, dict) or not button.get("enabled", True):
            continue
        action = menu_action_of_button(button)
        if not action:
            continue
        if action == "admin_panel" and not is_admin(user_id):
            continue
        if button.get("admin_only") and not is_admin(user_id):
            continue
        item = _render_menu_button(button)
        if not item:
            continue
        used_actions.add(action)
        current.append(item)
        if len(current) >= per_row:
            kb.append(current)
            current = []
    if current:
        kb.append(current)
    # Admins must always be able to reach the admin panel.
    if is_admin(user_id) and "admin_panel" not in used_actions:
        kb.append([{"text": "Admin Panel", "icon_custom_emoji_id": DEFAULT_BUTTON_EMOJI["admin_panel"], "style": "danger"}])
    if not kb:
        kb = [[{"text": "GET NUMBER", "icon_custom_emoji_id": DEFAULT_BUTTON_EMOJI["get_number"], "style": "primary"}]]
    return {"keyboard": kb, "resize_keyboard": True}


def resolve_menu_action(text):
    """Map incoming text to a menu action (works even after renaming buttons)."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    key = re.sub(r"\s+", " ", raw).casefold()
    for button in get_menu_buttons():
        if not isinstance(button, dict):
            continue
        label = re.sub(r"\s+", " ", str(button.get("label", ""))).strip().casefold()
        if label and label == key:
            action = menu_action_of_button(button)
            if action:
                return action
    return LEGACY_MENU_ACTION_BY_TEXT.get(key.replace("\U0001f510", "").strip(), "")


def build_group_otp_keyboard(otp, group):
    """Group copy button never reveals the real code; the user inbox gets it."""
    kb = [[{
        "text": "not your code",
        "icon_custom_emoji_id": "5353022963132174959",
        "copy_text": {"text": "not your code"},
        "style": "danger",
    }]]
    for btn in (group or {}).get("buttons", []):
        if not isinstance(btn, dict):
            continue
        b_obj = {"text": btn.get("text", ""), "url": btn.get("url", ""), "style": "primary"}
        if "icon_custom_emoji_id" in btn:
            b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
        kb.append([b_obj])
    return {"inline_keyboard": kb}


def render_group_otp_message(group, display_num, app_full_name, lang, prem_html, otp, random_style=None, sms=""):
    """Group message in the global style, or in that group's own style."""
    style_id = str((group or {}).get("style") or "auto")
    if style_id in ("", "auto"):
        style_id = None
    # 🎲 All mode: every group of this delivery shares one randomly picked style.
    if style_id == RANDOM_OTP_STYLE_ID or (style_id is None and active_otp_style_id(True) == RANDOM_OTP_STYLE_ID):
        style_id = str(((random_style or next_random_otp_style("group")) or {}).get("id") or OTP_STYLE_LIBRARY[0]["id"])
    return render_body_text(format_otp_display(
        display_num, app_full_name, lang, masked=True, prem_html=prem_html,
        otp=otp, style_id=style_id, for_group=True, sms=sms,
    ))


def send_otp_to_groups(num, otp, app_full_name, lang, prem_html, display_num, panel_name="", sms=""):
    """Send one OTP to every OTP group. Returns how many groups accepted it."""
    group_ok = 0
    groups = bot_settings.get("fw_groups", []) or []
    # 🎲 All mode: pick ONE style for this OTP so every group sees the same card,
    # and the next OTP gets a different one.
    random_style = None
    if active_otp_style_id(True) == RANDOM_OTP_STYLE_ID or any(
        str((g or {}).get("style") or "auto") == RANDOM_OTP_STYLE_ID for g in groups
    ):
        random_style = next_random_otp_style("group")
    for fw in groups:
        try:
            msg = render_group_otp_message(fw, display_num, app_full_name, lang, prem_html, otp,
                                           random_style=random_style, sms=sms)
            kb = build_group_otp_keyboard(otp, fw)
            res = send_message(fw["chat_id"], msg, reply_markup=kb)
            if res.get("ok"):
                group_ok += 1
            else:
                print(f"❌ Group send failed [{fw['chat_id']}]: {res.get('description', 'Unknown error')}")
        except Exception as exc:
            print(f"❌ Group render error [{fw.get('chat_id')}]: {str(exc)[:80]}")
    return group_ok


# ==========================================
# Admin UI: OTP message style manager
# ==========================================


# ==========================================
# OTP pipeline helpers (MRSXSMS)
# ==========================================
otp_pipeline_stats = {}
otp_pipeline_events = deque(maxlen=80)


def _otp_stats_for(panel_name):
    key = str(panel_name or "Panel")
    stats = otp_pipeline_stats.get(key)
    if not isinstance(stats, dict):
        stats = {
            "polls": 0, "fetched": 0, "user": 0, "group": 0, "unmatched": 0,
            "errors": 0, "last_poll": 0, "last_note": "", "last_error": "",
        }
        otp_pipeline_stats[key] = stats
    return stats


def _otp_log_event(panel_name, number, otp, owners, groups, delivered):
    otp_pipeline_events.append({
        "time": time.time(),
        "panel": str(panel_name or "Panel"),
        "number": str(number or ""),
        "otp": str(otp or ""),
        "owners": list(owners or []),
        "groups": int(groups or 0),
        "delivered": bool(delivered),
    })


def _numbers_match(left, right):
    a = str(left or "").replace("+", "").replace(" ", "").replace("-", "").strip()
    b = str(right or "").replace("+", "").replace(" ", "").replace("-", "").strip()
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) >= 8 and a.endswith(b[-8:]):
        return True
    if len(b) >= 8 and b.endswith(a[-8:]):
        return True
    return False


def find_otp_owners(num):
    """Return every user that owns this number (live session + saved assignments).

    Numbers are stored in voltx_assigned_numbers, so ownership survives bot
    restarts. Legacy Nexa assignments are still read from nexa_assigned_numbers.
    """
    owners = []
    for uid, session_data in list(user_active_sessions.items()):
        for act_num in session_data.get("nums", []):
            if _numbers_match(act_num, num):
                owners.append(uid)
                break
    if not owners:
        for source in (voltx_assigned_numbers, nexa_assigned_numbers):
            try:
                items = list(source.items())
            except Exception:
                continue
            for saved_num, owner in items:
                if _numbers_match(saved_num, num):
                    owners.append(owner)
    return list(dict.fromkeys([owner for owner in owners if owner]))


def extract_number_panel_otps(payload):
    """Normalise an MRSXSMS getmsg response into OTP records."""
    records = []
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        candidates = [payload.get("otps"), payload.get("results"), payload.get("records")]
        data = payload.get("data")
        if isinstance(data, list):
            candidates.insert(0, data)
        elif isinstance(data, dict):
            candidates = [data.get("otps"), data.get("data"), data.get("list"),
                          data.get("results"), data.get("records")] + candidates
        for candidate in candidates:
            if isinstance(candidate, list):
                records = candidate
                break
    items = []
    for record in records:
        if not isinstance(record, dict):
            continue
        number = str(
            record.get("number") or record.get("full_number") or record.get("no_plus_number")
            or record.get("phone") or record.get("mobile") or ""
        ).strip()
        message = str(
            record.get("message") or record.get("sms") or record.get("text")
            or record.get("msg") or record.get("body") or ""
        ).strip()
        otp = str(record.get("otp") or record.get("code") or "").strip()
        if not otp and message:
            otp = extract_otp_code(message)
        unique = str(record.get("otp_id") or record.get("id") or "").strip()
        if not unique:
            unique = f"{number}|{otp}|{message[:40]}"
        if not number and not message:
            continue
        items.append({
            "number": number.replace("+", "").replace(" ", "").strip(),
            "otp": otp,
            "message": message,
            "unique": unique,
            "raw": record,
        })
    return items


def normalize_lookup_name(value):
    """Names used for service/country lookups should be case-insensitive."""
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()

def service_names_equal(left, right):
    return normalize_lookup_name(left) == normalize_lookup_name(right)

def country_names_equal(left, right):
    left_key = normalize_lookup_name(left)
    right_key = normalize_lookup_name(right)
    if left_key == right_key:
        return True
    return normalize_lookup_name(canonical_country_name(left)) == normalize_lookup_name(canonical_country_name(right))

def canonical_service_name(service):
    """Use the premium app's display name when one exists."""
    clean = re.sub(r"\s+", " ", str(service or "").strip())
    normalized = normalize_lookup_name(clean)
    for app_key, app_data in bot_settings.get("premium_apps", {}).items():
        app_name = app_data.get("name", app_key)
        if normalized in {normalize_lookup_name(app_key), normalize_lookup_name(app_name)}:
            return str(app_name).strip()
    return clean

def canonical_country_name(country):
    """Use one display name for country aliases such as BD/BANGLADESH."""
    clean = re.sub(r"\s+", " ", str(country or "").strip())
    normalized = normalize_lookup_name(clean)
    for code, info in COUNTRY_DB.items():
        if normalized in {normalize_lookup_name(code), normalize_lookup_name(info.get("iso")), normalize_lookup_name(info.get("name"))}:
            return info["name"]
    for code, info in bot_settings.get("premium_flags", {}).items():
        if normalized in {normalize_lookup_name(code), normalize_lookup_name(info.get("iso")), normalize_lookup_name(info.get("name"))}:
            return info.get("name", clean)
    return clean


def get_available_services():
    service_groups = {}
    all_services = []
    for panel in bot_settings.get("panels", []):
        if is_number_api_panel(panel):
            for service_name, countries in get_panel_services(panel).items():
                if is_panel_service_hidden(panel, service_name):
                    continue
                if any(
                    ranges and not is_panel_country_hidden(panel, service_name, country_name)
                    for country_name, ranges in (countries or {}).items()
                ):
                    all_services.append(service_name)
    for service in all_services:
        if service:
            key = normalize_lookup_name(service)
            service_groups.setdefault(key, []).append(service)

    return sorted(
        [canonical_service_name(names[0]) for names in service_groups.values()],
        key=lambda name: (str(name).isdigit(), str(name).casefold()),
    )

SERVICE_PAGE_SIZE = 30
COUNTRY_PAGE_SIZE = 40

def get_service_selection_ui(page=0):
    c_msg = bot_settings["custom_messages"].get("get_number", {})
    txt = render_body_text(c_msg.get("text", f"{PEM['pin']} Select Service"))
    apps_db = bot_settings.get("premium_apps", {})
    kb = []

    services = get_available_services()
    total_pages = max(1, (len(services) + SERVICE_PAGE_SIZE - 1) // SERVICE_PAGE_SIZE)
    page = max(0, min(int(page or 0), total_pages - 1))
    start = page * SERVICE_PAGE_SIZE
    for service in services[start:start + SERVICE_PAGE_SIZE]:
        emoji_id = "5352694861990501856"
        for app_key, app_data in apps_db.items():
            if service.upper() == app_key or service.upper() in app_key or app_key in service.upper():
                if "id" in app_data:
                    emoji_id = app_data["id"]
                    break
        kb.append([{"text": f"{service}", "icon_custom_emoji_id": emoji_id, "callback_data": f"g_s_{service}", "style": "primary"}])

    nav = []
    if page > 0:
        nav.append({"text": "◀️ Prev", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"svc_pg_{page - 1}", "style": "primary"})
    if page + 1 < total_pages:
        nav.append({"text": "Next ▶️", "icon_custom_emoji_id": "5192812028632274956", "callback_data": f"svc_pg_{page + 1}", "style": "primary"})
    if nav:
        nav.append({"text": f"{page + 1}/{total_pages}", "callback_data": "ignore", "style": "primary"})
        kb.append(nav)

    for button in c_msg.get("buttons", []):
        button_copy = button.copy()
        if "style" not in button_copy:
            button_copy["style"] = "primary"
        kb.append([button_copy])
    kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
    return txt, {"inline_keyboard": kb}

def get_country_selection_ui(service, page=0):
    options = []
    seen_options = set()

    def add_option(country, source, panel_idx=None, label=""):
        key = (
            normalize_lookup_name(country),
            source,
            panel_idx,
        )
        if key in seen_options:
            return
        seen_options.add(key)
        options.append({
            "country": country,
            "source": source,
            "panel_idx": panel_idx,
            "label": label,
        })

    for option in get_number_source_options(service):
        add_option(
            option["country"],
            option["source"],
            option.get("panel_idx"),
            option.get("label", ""),
        )

    options.sort(
        key=lambda item: (
            str(item["country"]).casefold(),
            str(item.get("label", "")).casefold(),
        )
    )

    c_msg = bot_settings["custom_messages"].get("select_country", {})
    raw_txt = c_msg.get("text", "📌 Select a country for {service}:").replace("{service}", service)
    txt = render_body_text(raw_txt)
    flags_db = bot_settings.get("premium_flags", {})
    kb = []

    total_pages = max(1, (len(options) + COUNTRY_PAGE_SIZE - 1) // COUNTRY_PAGE_SIZE)
    page = max(0, min(int(page or 0), total_pages - 1))
    start = page * COUNTRY_PAGE_SIZE

    country_buttons = []
    for option_index, option in enumerate(options[start:start + COUNTRY_PAGE_SIZE]):
        country = option["country"]
        emoji_id = DEFAULT_FLAG_CUSTOM_EMOJI_ID
        for _, flag_data in flags_db.items():
            iso = flag_data.get("iso", "").upper()
            name = flag_data.get("name", "").upper()
            if country.upper() == iso or country.upper() == name or country.upper() in name or name in country.upper():
                if "id" in flag_data:
                    emoji_id = flag_data["id"]
                    break
        # Keep the provider source invisible to users. Duplicate countries
        # intentionally remain as separate identical buttons; their callback
        # data silently carries the owning panel index.
        button_text = country
        if option.get("source") == "panel":
            callback_data = f"g_c_{service}_{country}__P{option['panel_idx']}"
        else:
            callback_data = f"g_c_{service}_{country}__S{option['source']}"
        country_buttons.append({
            "text": button_text,
            "icon_custom_emoji_id": emoji_id,
            "callback_data": callback_data,
            "style": "success",
        })

    # Show two country buttons per row instead of one country per line.
    for index in range(0, len(country_buttons), 2):
        kb.append(country_buttons[index:index + 2])

    nav = []
    if page > 0:
        nav.append({"text": "◀️ Prev", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"cn_pg_{page - 1}_{service}", "style": "primary"})
    if page + 1 < total_pages:
        nav.append({"text": "Next ▶️", "icon_custom_emoji_id": "5192812028632274956", "callback_data": f"cn_pg_{page + 1}_{service}", "style": "primary"})
    if nav:
        nav.append({"text": f"{page + 1}/{total_pages}", "callback_data": "ignore", "style": "primary"})
        kb.append(nav)

    for button in c_msg.get("buttons", []):
        button_copy = button.copy()
        if "style" not in button_copy:
            button_copy["style"] = "primary"
        kb.append([button_copy])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "change_service", "style": "danger"}])
    return txt, {"inline_keyboard": kb}

def get_otp_link():
    try:
        return str(bot_settings.get("otp_link") or "").strip()
    except Exception:
        return ""


def otp_group_row():
    """OTP Group button, or nothing when the link is empty (empty url breaks the keyboard)."""
    link = get_otp_link()
    if not link.startswith(("http://", "https://", "tg://")):
        return []
    return [sys_button("otp_group", url=link)]


def waiting_sms_cc_button(remove_cc=False):
    return [{
        "text": "Return CC" if remove_cc else "remove CC",
        "icon_custom_emoji_id": "5336972142066047577",
        "callback_data": "toggle_cc",
        "style": "primary",
    }]

def waiting_sms_navigation_buttons(remove_cc=False):
    return [[
        sys_button("change_service", callback_data="change_service"),
        sys_button("change_country", callback_data="change_country"),
    ]]

WAITING_ACTION_DEFS = [
    ("cc", "🔄 CC toggle (remove CC / Return CC)"),
    ("change_number", "📱 Change Number"),
    ("otp_group", "💬 OTP Group link"),
    ("nav", "🔀 Change App / Change Country"),
    ("custom", "➕ Custom buttons"),
    ("close", "✖️ Close"),
]
DEFAULT_WAITING_ACTIONS = {key: True for key, _label in WAITING_ACTION_DEFS}




def waiting_action_flags():
    """Per-button visibility for the Waiting screen. Number buttons are never in here."""
    flags = dict(DEFAULT_WAITING_ACTIONS)
    saved = bot_settings.get("waiting_buttons")
    if isinstance(saved, dict):
        for key in list(flags.keys()):
            if key in saved:
                try:
                    flags[key] = bool(saved[key])
                except Exception:
                    pass
    return flags


def waiting_action_enabled(key):
    try:
        return bool(waiting_action_flags().get(key, True))
    except Exception:
        return True




def waiting_action_rows(change_callback=None, remove_cc=False, custom_menu="get_number"):
    """Tail rows of the Waiting screen.

    Only the action buttons are filtered here — the number (copy) buttons and the
    app/service header are added by the caller and therefore can never be hidden.
    """
    flags = waiting_action_flags()
    rows = []

    if flags.get("cc", True):
        rows.append(waiting_sms_cc_button(remove_cc=remove_cc))

    if flags.get("change_number", True):
        row = [sys_button("change_number", callback_data=change_callback)] if change_callback else []
        if flags.get("otp_group", True):
            row = row + otp_group_row()
        if row:
            rows.append(row)
    elif flags.get("otp_group", True):
        link_row = otp_group_row()
        if link_row:
            rows.append(link_row)

    if flags.get("nav", True):
        rows.extend(waiting_sms_navigation_buttons(remove_cc=remove_cc))

    if flags.get("custom", True):
        for c_btn in (bot_settings.get("custom_messages", {}).get(custom_menu, {}) or {}).get("buttons", []) or []:
            if not isinstance(c_btn, dict):
                continue
            button_copy = dict(c_btn)
            button_copy.setdefault("style", "primary")
            rows.append([button_copy])

    if flags.get("close", True):
        rows.append([sys_button("close", callback_data="close_msg")])

    return rows






def format_waiting_number(num, remove_cc=False):
    """Format a waiting-screen number with or without its country code."""
    clean = str(num or "").replace("+", "").replace(" ", "").replace("-", "")
    if remove_cc:
        dial_code, _ = _find_dial_code(clean)
        local_number = clean[len(dial_code):] if dial_code else clean
        return local_number or clean
    return f"+{clean}" if clean else ""

def waiting_sms_keyboard(session):
    """Build the complete Waiting For SMS keyboard for CC toggle refreshes."""
    nums = session.get("nums", [])
    service = session.get("service")
    remove_cc = session.get("remove_cc", False)
    flags_db = bot_settings.get("premium_flags", {})
    kb = []

    if service:
        app_full_name, _ = get_service_info_html(service)
        emoji_id_srv = "5337302974806922068"
        for app_key, app_data in bot_settings.get("premium_apps", {}).items():
            app_name = app_data.get("name", app_key)
            if service_names_equal(service, app_key) or service_names_equal(service, app_name):
                if "id" in app_data:
                    emoji_id_srv = app_data["id"]
                break
        kb.append([{"text": f"{app_full_name}", "icon_custom_emoji_id": emoji_id_srv, "callback_data": "ignore", "style": "success"}])

    for num in nums:
        _, iso = get_flag_and_code(num)
        display_num = format_waiting_number(num, remove_cc=remove_cc)
        emoji_id = DEFAULT_FLAG_CUSTOM_EMOJI_ID
        for flag_data in flags_db.values():
            if iso == flag_data.get("iso"):
                if "id" in flag_data:
                    emoji_id = flag_data["id"]
                break
        kb.append([{"text": display_num, "icon_custom_emoji_id": emoji_id, "copy_text": {"text": display_num}, "style": "primary"}])

    # Action buttons (CC toggle / Change Number / nav / custom / close) are
    # filtered by the admin's hide-show settings; numbers above are untouched.
    kb.extend(waiting_action_rows(
        session.get("change_callback"),
        remove_cc=remove_cc,
        custom_menu=session.get("custom_menu", "get_number"),
    ))
    return kb

def get_admin_text():
    users_count = len(all_known_users) # 🌟 Zero Cost User Count!

    txt = f"""
{PEM['admin']} <b>ADMIN CONTROL PANEL</b> {PEM['admin']}
━━━━━━━━━━━━━━━━━━

{PEM['graph']} <b>DATABASE OVERVIEW</b>
— — — — — — — — — —
{PEM['user']} Users      » {users_count}
{PEM['ok']} Numbers Assigned » {total_assigned_stats}

{PEM['money']} Pending Withdrawals » {wd_stats()['pending']} (total {wd_stats()['pending_amount']} ৳)

{PEM['gear']} <b>BUILD</b> » {BOT_BUILD}
"""
    return render_body_text(txt)

def admin_panel_keyboard():
    return {"inline_keyboard": [
        [{"text": "LEADER BOARD SYSTEM", "icon_custom_emoji_id": "5353032893096567467", "callback_data": "lb_main", "style": "success"}],
        [{"text": "Broadcast", "icon_custom_emoji_id": "5789428375261023681", "callback_data": "broadcast_msg", "style": "success"},
         {"text": "System", "icon_custom_emoji_id": "5420155432272438703", "callback_data": "system_settings", "style": "primary"}],
        [{"text": f"💰 Withdraw Pending ({wd_stats()['pending']})", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "wd_pending", "style": "danger" if wd_stats()['pending'] else "primary"},
         {"text": "📜 Withdraw History", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "wd_menu", "style": "primary"}],
        [{"text": "💾 Backup / Restore (Download · Import)", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "backup_menu", "style": "success"}],
        [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]
    ]}

def system_settings_keyboard():
    return {"inline_keyboard": [
        [{"text": "Force Join System", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "manage_fj", "style": "primary"},
         {"text": "Admin Management", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "manage_admins", "style": "danger"}],
        [{"text": "OTP Group", "icon_custom_emoji_id": "5190447043545438788", "callback_data": "manage_otp_groups", "style": "danger"},
         {"text": "User Management", "icon_custom_emoji_id": "5193063022226086560", "callback_data": "user_management", "style": "primary"}],
        [{"text": f"Console SMS → Group: {'ON ✅' if bot_settings.get('console_to_group', True) else 'OFF ❌'}", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "toggle_console_group", "style": "success" if bot_settings.get('console_to_group', True) else "danger"}],
        [{"text": "MRSXSMS Panel", "icon_custom_emoji_id": "5336879280578138635", "callback_data": "manage_panels", "style": "danger"}],
        [{"text": "Ariyan Control", "icon_custom_emoji_id": "5193100774988617665", "callback_data": "abhi_control", "style": "primary"},
         {"text": "Premium Emoji", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "manage_emojis", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]
    ]}

def get_user_management_text():
    # 🌟 Fast & Free User Management Stats!
    total = len(all_known_users)
    
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    txt = f"""➖➖➖➖➖➖➖➖
《 👋 USER VIEW 》
➖➖➖➖➖➖➖➖
📊 LIVE STATISTICS:
➖➖➖➖➖➖➖➖
🫂 TOTAL USERS: {total}
✅ VERIFIED USERS: (Hidden to save DB Cost)
🚫 BANNED USERS: (Hidden to save DB Cost)
➖➖➖➖➖➖➖➖
⌛ UPDATED: {now_str}"""
    return render_body_text(txt)

def user_management_keyboard():
    return {"inline_keyboard": [
        [{"text": "Manage Balance", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "um_manage_balance", "style": "primary"},
         {"text": "Ban/Unban User", "icon_custom_emoji_id": "5334807341109908955", "callback_data": "um_ban_unban", "style": "danger"}],
        [{"text": "User Profile", "icon_custom_emoji_id": "5352861489541714456", "callback_data": "um_user_profile", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def generate_emoji_txt(kind="flags"):
    """Build a TXT file for premium flags/apps that round-trips with the uploader."""
    lines = []
    if kind == "flags":
        for code, info in bot_settings.get("premium_flags", {}).items():
            if not isinstance(info, dict):
                continue
            emoji_id = str(info.get("id", "") or "")
            if not emoji_id:
                continue
            char = str(info.get("char", "") or "")
            name = str(info.get("name", "") or code)
            iso = str(info.get("iso", "") or "")
            payload = json.dumps({"emoji": char, "id": emoji_id}, ensure_ascii=False)
            lines.append(f"{name} ({code}) ({iso}) {char} {payload}")
    else:
        for key, info in bot_settings.get("premium_apps", {}).items():
            if not isinstance(info, dict):
                continue
            emoji_id = str(info.get("id", "") or "")
            if not emoji_id:
                continue
            char = str(info.get("char", "") or "")
            name = str(info.get("name", "") or key)
            payload = json.dumps({"emoji": char, "id": emoji_id}, ensure_ascii=False)
            lines.append(f"{name} {char} {payload}")
    return "\n".join(lines).strip()


def emoji_settings_keyboard():
    return {"inline_keyboard": [
        [{"text": "Upload Flags (TXT)", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "up_flags_txt", "style": "primary"},
         {"text": "Download Flags", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_flags_txt", "style": "success"}],
        [{"text": "Upload Services (TXT)", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "up_apps_txt", "style": "primary"},
         {"text": "Download Services", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_apps_txt", "style": "success"}],
        [{"text": "Delete All Flags", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "del_all_flags", "style": "danger"},
         {"text": "Add Single Emoji", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_single_emoji", "style": "success"}],
        [{"text": "🚩 Reset To Default Flag Pack", "icon_custom_emoji_id": DEFAULT_FLAG_CUSTOM_EMOJI_ID, "callback_data": "flag_pack_reset", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
    ]}

def fj_settings_keyboard():
    status_text = 'ON' if bot_settings['fj_on'] else 'OFF'
    status_icon = "5352694861990501856" if bot_settings['fj_on'] else "5318840353510408444"
    kb = [[{"text": f"STATUS: {status_text}", "icon_custom_emoji_id": status_icon, "callback_data": "toggle_fj", "style": "primary"}]]
    for idx, entry in enumerate(bot_settings["fj_channels"]):
        info = _get_fj_info(entry)
        ch_type = info.get("type", "channel")
        title = info.get("title", str(info.get("chat_id", "")))
        is_priv = info.get("is_private", False)
        type_tag = "Channel" if ch_type == "channel" else "Group"
        priv_tag = "Private" if is_priv else "Public"
        btn_label = f"{title} [{type_tag} | {priv_tag}]"
        kb.append([{"text": btn_label, "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_fj_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Channel / Group", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_fj", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}])
    return {"inline_keyboard": kb}

def admin_settings_keyboard():
    kb = []
    for idx, adm in enumerate(bot_settings["admins"]):
        text_btn = f"Owner: {adm}" if adm == OWNER_ID else f"Delete: {adm}"
        icon_id = "5353032893096567467" if adm == OWNER_ID else "5420130255174145507"
        cb_data = "ignore" if adm == OWNER_ID else f"del_adm_{idx}"
        kb.append([{"text": text_btn, "icon_custom_emoji_id": icon_id, "callback_data": cb_data, "style": "danger" if adm != OWNER_ID else "primary"}])
    kb.append([{"text": "Add Admin", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_adm", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}])
    return {"inline_keyboard": kb}

def otp_groups_list_keyboard():
    kb = [[{"text": "Edit OTP Button Link", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "edit_otp_link", "style": "primary"}]]
    for idx, fg in enumerate(bot_settings["fw_groups"]):
        kb.append([
            {"text": f"Group: {fg['chat_id']}", "icon_custom_emoji_id": "5193063022226086560", "callback_data": f"manage_fw_{idx}", "style": "primary"},
        ])
    kb.append([{"text": "Add Forward Group", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_fw", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}])
    return {"inline_keyboard": kb}

def specific_fw_group_keyboard(idx):
    group = bot_settings["fw_groups"][idx]
    kb = []
    for b_idx, btn in enumerate(group.get("buttons", [])):
        kb.append([{"text": f"Del: {btn['text']}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_fwbtn_{idx}_{b_idx}", "style": "danger"}])
    
    kb.append([{"text": "Add Inline Button", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"add_fwbtn_{idx}", "style": "success"}])
    kb.append([{"text": "Delete Entire Group", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"del_fw_{idx}", "style": "danger"}])
    kb.append([{"text": "Back to Groups", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "primary"}])
    return {"inline_keyboard": kb}

def abhi_control_keyboard():
    w_status = "ON" if bot_settings["withdraw_on"] else "OFF"
    sup_status = "ON" if bot_settings.get("support_link") else "OFF"
    grp_status = "ON" if bot_settings.get("w_group") else "OFF"
    return {"inline_keyboard": [
        [{"text": f"WITHDRAW: {w_status}", "icon_custom_emoji_id": "5348469219761626211", "callback_data": "abhi_toggle_w", "style": "primary"}],
        [{"text": f"MIN WITHDRAW: {bot_settings['min_withdraw']}", "icon_custom_emoji_id": "5352877703043258544", "callback_data": "abhi_min_w", "style": "success"},
         {"text": f"OTP REWARD: {bot_settings['otp_reward']}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "abhi_otp_r", "style": "primary"}],
        [{"text": f"REFER REWARD: {bot_settings['refer_reward']}", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "abhi_ref_r", "style": "success"},
         {"text": f"COOLDOWN: {bot_settings['cooldown']}s", "icon_custom_emoji_id": "5337172996211648018", "callback_data": "abhi_cool", "style": "primary"}],
        [{"text": f"NUM/REQ: {bot_settings['num_req']}", "icon_custom_emoji_id": "6217644551771790254", "callback_data": "abhi_num_req", "style": "success"}],
        [{"text": f"SUPPORT LINK: {sup_status}", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "abhi_sup_link", "style": "success"},
         {"text": "W. METHODS", "icon_custom_emoji_id": "5190899075968441286", "callback_data": "manage_w_methods", "style": "primary"}],
        [{"text": f"W. GROUP: {grp_status}", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "abhi_w_group", "style": "success"},
         {"text": "BACK", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}],
        [{"text": "👨‍💻 Main Developer", "icon_custom_emoji_id": "5353027129250453493", "callback_data": "main_developer", "style": "primary"}],
        [{"text": f"✨ Premium Emoji: {'ON ✅' if bot_settings.get('premium_emoji_on') else 'OFF ❌'}", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "abhi_toggle_prem_emoji", "style": "success" if bot_settings.get("premium_emoji_on") else "danger"}]
    ]}

def w_methods_keyboard():
    kb = []
    for idx, m in enumerate(bot_settings["w_methods"]):
        kb.append([{"text": f"Delete: {m}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_wm_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Method", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_wm", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "abhi_control", "style": "primary"}])
    return {"inline_keyboard": kb}

def typed_panels_list_keyboard(p_type):
    kb = []
    for idx, p in enumerate(bot_settings["panels"]):
        if p.get("type") != p_type: continue
        action_text = f"Turn OFF {panel_name(p)}" if panel_status(p) == 'ON' else f"Turn ON {panel_name(p)}"
        action_icon = "5318840353510408444" if panel_status(p) == 'ON' else "5192812028632274956"
        icon_id = "5420155432272438703" 
        kb.append([
            {"text": action_text, "icon_custom_emoji_id": action_icon, "callback_data": f"tog_pnl_{idx}", "style": "danger" if panel_status(p) == 'ON' else "success"},
            {"text": f"{panel_name(p)}", "icon_custom_emoji_id": icon_id, "callback_data": f"conf_pnl_{idx}", "style": "primary"}
        ])
    add_cb = "add_mrsxsms_panel"
    del_cb = "list_del_mrsxsms"
    kb.append([{"text": "Add New Provider", "icon_custom_emoji_id": "5420323438508155202", "callback_data": add_cb, "style": "success"}])
    kb.append([{"text": "Delete Provider", "icon_custom_emoji_id": "5336944168944047463", "callback_data": del_cb, "style": "danger"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_panels", "style": "primary"}])
    return {"inline_keyboard": kb}

def panel_config_keyboard(idx):
    p = bot_settings["panels"][idx]
    kb = []
    action_text = "Turn OFF" if panel_status(p) == 'ON' else "Turn ON"
    action_icon = "5318840353510408444" if panel_status(p) == 'ON' else "5192812028632274956"
    kb.append([{"text": action_text, "icon_custom_emoji_id": action_icon, "callback_data": f"tog_pnl_{idx}", "style": "danger" if panel_status(p) == 'ON' else "success"}])
    kb.append([{"text": "🌐 Set Base URL", "icon_custom_emoji_id": "5336972142066047577", "callback_data": f"set_p_vbase_{idx}", "style": "primary"}])
    kb.append([{"text": "🔑 Set API Key", "icon_custom_emoji_id": "5353022963132174959", "callback_data": f"set_p_vkey_{idx}", "style": "primary"}])
    kb.append([{"text": "🔧 Manage MRSXSMS Services", "icon_custom_emoji_id": "5192739271886282680", "callback_data": f"pvs_manage_{idx}", "style": "success"}])
    kb.append([{"text": "🔄 Refresh Added Services", "icon_custom_emoji_id": "5192812028632274956", "callback_data": f"sync_p_srv_{idx}", "style": "primary"}])
    kb.append([{"text": "Test Connection", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"test_p_conn_{idx}", "style": "success"}])
    kb.append([{"text": "Back to Providers", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_mrsxsms_panels", "style": "danger"}])
    return {"inline_keyboard": kb}

def panel_services_manager_view(panel_idx, notice=""):
    panel = get_number_panel_for_source(panel_idx)
    if not panel:
        return "❌ Panel not found.", {"inline_keyboard": []}
    kb = [
        [{
            "text": "➕ Add Service",
            "icon_custom_emoji_id": "5420323438508155202",
            "callback_data": f"pvs_add_srv_{panel_idx}",
            "style": "success",
        }],
        [{
            "text": "👁 Hide/Show Services",
            "icon_custom_emoji_id": "5352552689983067014",
            "callback_data": f"pvs_visibility_{panel_idx}",
            "style": "primary",
        }],
        [{
            "text": "Back",
            "icon_custom_emoji_id": "5267490665117275176",
            "callback_data": f"conf_pnl_{panel_idx}",
            "style": "danger",
        }],
    ]
    provider = panel.get("type", "Number Panel").replace(" Panel", "")
    notice_line = f"{notice}\n\n" if notice else ""
    return (
        f"📦 <b>{provider} Services</b>\n\n"
        f"{notice_line}"
        f"<i>➕ Add Service-এ service-এর নাম লিখুন (যেমন: Facebook) — ওই service-এর সব country এসে যাবে।</i>\n"
        f"<i>Add করা service বা country hide করতে 👁 Hide/Show Services ব্যবহার করুন।</i>",
        {"inline_keyboard": kb},
    )

def panel_services_visibility_view(panel_idx, notice=""):
    panel = get_number_panel_for_source(panel_idx)
    if not panel:
        return "❌ Panel not found.", {"inline_keyboard": []}
    services = get_panel_service_items(panel)
    kb = []
    for service_idx, (service, countries) in enumerate(services):
        hidden = is_panel_service_hidden(panel, service)
        kb.append([
            {
                "text": f"📦 {service} ({len(countries or {})} countries)" + (" · hidden" if hidden else ""),
                "icon_custom_emoji_id": "5192739271886282680",
                "callback_data": f"pvs_srv_{panel_idx}_{service_idx}",
                "style": "primary",
            },
            {
                "text": "Show" if hidden else "Hide",
                "icon_custom_emoji_id": "5352694861990501856" if hidden else "5422557736330106570",
                "callback_data": f"pvs_tgl_srv_{panel_idx}_{service_idx}",
                "style": "success" if hidden else "danger",
            },
        ])
    kb.append([{
        "text": "Back",
        "icon_custom_emoji_id": "5267490665117275176",
        "callback_data": f"pvs_manage_{panel_idx}",
        "style": "danger",
    }])
    provider = panel.get("type", "Number Panel").replace(" Panel", "")
    notice_line = f"{notice}\n\n" if notice else ""
    return (
        f"👁 <b>{provider} Services — Hide/Show</b>\n\n"
        f"{notice_line}"
        f"<i>Service hide করলে user-দের কাছে পুরো platform আর দেখাবে না।</i>\n"
        f"<i>Country hide করতে service-এ ঢুকে দেশের পাশে Hide চাপুন।</i>",
        {"inline_keyboard": kb},
    )

def panel_service_countries_view(panel_idx, service_idx):
    panel = get_number_panel_for_source(panel_idx)
    if not panel:
        return "❌ Panel not found.", {"inline_keyboard": []}
    services = get_panel_service_items(panel)
    if not (0 <= service_idx < len(services)):
        return "❌ Service not found.", {"inline_keyboard": []}
    service, countries = services[service_idx]
    kb = []
    for country_idx, (country, ranges) in enumerate((countries or {}).items()):
        hidden = is_panel_country_hidden(panel, service, country)
        kb.append([
            {
                "text": f"🏳️ {country} ({len(ranges or [])} ranges)" + (" · hidden" if hidden else ""),
                "icon_custom_emoji_id": DEFAULT_FLAG_CUSTOM_EMOJI_ID,
                "callback_data": f"pvs_cnt_{panel_idx}_{service_idx}_{country_idx}",
                "style": "primary",
            },
            {
                "text": "Show" if hidden else "Hide",
                "icon_custom_emoji_id": "5352694861990501856" if hidden else "5422557736330106570",
                "callback_data": f"pvs_tgl_cnt_{panel_idx}_{service_idx}_{country_idx}",
                "style": "success" if hidden else "danger",
            },
        ])
    kb.append([{
        "text": "➕ Add Country",
        "icon_custom_emoji_id": "5420323438508155202",
        "callback_data": f"pvs_add_cnt_{panel_idx}_{service_idx}",
        "style": "success",
    }])
    kb.append([{
        "text": "🗑 Delete Service",
        "icon_custom_emoji_id": "5422557736330106570",
        "callback_data": f"pvs_del_srv_{panel_idx}_{service_idx}",
        "style": "danger",
    }])
    kb.append([{
        "text": "Back",
        "icon_custom_emoji_id": "5267490665117275176",
        "callback_data": f"pvs_manage_{panel_idx}",
        "style": "primary",
    }])
    return (
        f"🌍 <b>{panel.get('name', 'Panel')} → {service}</b>\n"
        f"<i>These countries and ranges belong to this panel only.</i>",
        {"inline_keyboard": kb},
    )

def panel_service_country_view(panel_idx, service_idx, country_idx):
    panel = get_number_panel_for_source(panel_idx)
    if not panel:
        return "❌ Panel not found.", {"inline_keyboard": []}
    services = get_panel_service_items(panel)
    if not (0 <= service_idx < len(services)):
        return "❌ Service not found.", {"inline_keyboard": []}
    service, countries = services[service_idx]
    countries = list((countries or {}).items())
    if not (0 <= country_idx < len(countries)):
        return "❌ Country not found.", {"inline_keyboard": []}
    country, ranges = countries[country_idx]
    kb = []
    for range_idx, range_value in enumerate(ranges or []):
        kb.append([{
            "text": f"❌ {range_value}",
            "icon_custom_emoji_id": "5422557736330106570",
            "callback_data": f"pvs_del_rng_{panel_idx}_{service_idx}_{country_idx}_{range_idx}",
            "style": "danger",
        }])
    kb.append([{
        "text": "➕ Add Range/Prefix",
        "icon_custom_emoji_id": "5420323438508155202",
        "callback_data": f"pvs_add_rng_{panel_idx}_{service_idx}_{country_idx}",
        "style": "success",
    }])
    kb.append([{
        "text": "🗑 Delete Country",
        "icon_custom_emoji_id": "5422557736330106570",
        "callback_data": f"pvs_del_cnt_{panel_idx}_{service_idx}_{country_idx}",
        "style": "danger",
    }])
    kb.append([{
        "text": "Back",
        "icon_custom_emoji_id": "5267490665117275176",
        "callback_data": f"pvs_srv_{panel_idx}_{service_idx}",
        "style": "primary",
    }])
    ranges_text = "\n".join(f"• <code>{r}</code>" for r in (ranges or []))
    if not ranges_text:
        ranges_text = "<i>No ranges yet</i>"
    return (
        f"📱 <b>{panel.get('name', 'Panel')} → {service} → {country}</b>\n\n"
        f"{ranges_text}",
        {"inline_keyboard": kb},
    )

def normalize_traffic_service(platform):
    value = str(platform or "").upper().strip()
    if "FACEBOOK" in value or "FACBOOK" in value or value == "FB":
        return "Facebook"
    if "INSTAGRAM" in value or value == "IG":
        return "Instagram"
    if "WHATSAPP" in value or "WHATS APP" in value:
        return "WhatsApp"
    if value == "IMO" or value.startswith("IMO ") or " IMO" in value:
        return "Imo"
    if "TIKTOK" in value:
        return "TikTok"
    return ""


def _console_cursor(payload):
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            for key in ("cursor", "max_id", "next_since"):
                try:
                    if data.get(key):
                        return int(data[key])
                except (TypeError, ValueError):
                    pass
        for key in ("cursor", "max_id", "next_since"):
            try:
                if payload.get(key):
                    return int(payload[key])
            except (TypeError, ValueError):
                pass
    return 0


def _append_query(url, query):
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{query}"


def fetch_traffic_console_messages(limit=100):
    """Read the live MRSXSMS console feed used by the Traffic screen."""
    for panel in bot_settings.get("panels", []):
        if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
            continue
        if panel.get("status") != "ON":
            continue
        base_url = normalize_mrsxsms_base_url(panel.get("base_url", ""))
        api_key = str(panel.get("api_key", "")).strip()
        if not base_url or not api_key:
            continue

        headers = get_number_panel_headers(panel)
        cursor = 0
        for latest_url in (f"{base_url}/api/console?latest=1", f"{base_url}/api/v1/console?latest=1"):
            try:
                latest_response = requests.get(latest_url, headers=headers, timeout=10)
                if latest_response.status_code == 200:
                    cursor = _console_cursor(latest_response.json())
                    if cursor:
                        break
            except Exception:
                continue
        since = max(0, cursor - int(limit))
        query = f"since={since}&limit={int(limit)}"

        urls = []
        configured = str(panel.get("traffic_url") or "").strip()
        if configured:
            urls.append(_append_query(get_number_panel_url(panel, "traffic_url"), query))
        urls.append(f"{base_url}/api/console?{query}")
        urls.append(f"{base_url}/api/v1/console?{query}")

        for url in urls:
            try:
                response = requests.get(url, headers=headers, timeout=12)
                if response.status_code != 200:
                    continue
                payload = response.json()
            except Exception:
                continue
            messages = []
            if isinstance(payload, dict):
                data = payload.get("data")
                if isinstance(data, dict):
                    messages = data.get("messages") or []
                if not messages:
                    messages = payload.get("messages") or []
            elif isinstance(payload, list):
                messages = payload
            if messages:
                return messages, panel, ""
    return [], None, "MRSXSMS console is not available right now."


def poll_mrsxsms_console_feed(panel):
    """Forward every new MRSXSMS console SMS to the OTP groups."""
    if not isinstance(panel, dict) or panel.get("type") != MRSXSMS_PANEL_TYPE:
        return 0
    if panel.get("status") != "ON":
        return 0
    base_url = normalize_mrsxsms_base_url(panel.get("base_url", ""))
    api_key = str(panel.get("api_key", "")).strip()
    if not base_url or not api_key:
        return 0

    headers = get_number_panel_headers(panel)
    cursor = int(panel.get("console_since", 0) or 0)
    if not cursor:
        # First run: skip old history and follow only new messages.
        for latest_url in (f"{base_url}/api/console?latest=1", f"{base_url}/api/v1/console?latest=1"):
            try:
                latest = requests.get(latest_url, headers=headers, timeout=10)
                if latest.status_code == 200:
                    cursor = _console_cursor(latest.json())
                    if cursor:
                        break
            except Exception:
                continue
        panel["console_since"] = cursor
        return 0

    query = f"since={cursor}&limit=100"
    urls = []
    configured = str(panel.get("traffic_url") or "").strip()
    if configured:
        urls.append(_append_query(get_number_panel_url(panel, "traffic_url"), query))
    urls.append(f"{base_url}/api/console?{query}")
    urls.append(f"{base_url}/api/v1/console?{query}")

    messages = []
    for url in urls:
        try:
            response = requests.get(url, headers=headers, timeout=12)
            if response.status_code != 200:
                continue
            payload = response.json()
        except Exception:
            continue
        if isinstance(payload, dict):
            data = payload.get("data")
            if isinstance(data, dict):
                messages = data.get("messages") or []
            if not messages:
                messages = payload.get("messages") or []
        elif isinstance(payload, list):
            messages = payload
        if messages:
            break

    if not messages:
        return 0

    forwarded = 0
    newest = cursor
    seen = panel.get("console_seen_ids")
    if not isinstance(seen, list):
        seen = []
        panel["console_seen_ids"] = seen

    for message in messages:
        if not isinstance(message, dict) or message.get("hidden"):
            continue
        try:
            message_id = int(message.get("id", 0) or 0)
        except (TypeError, ValueError):
            message_id = 0
        if message_id <= cursor or message_id in seen:
            continue
        newest = max(newest, message_id)
        seen.append(message_id)

        num = re.sub(r"\D", "", str(message.get("number") or message.get("range") or ""))
        msg_text = str(message.get("sms") or "").strip()
        otp = str(message.get("otp_code") or "").strip() or extract_otp_code(msg_text)
        if not num or not msg_text:
            continue

        unique_key = f"{num}_{otp}" if otp else f"CONSOLE_{message_id}"
        if unique_key in processed_otps:
            continue
        _track_processed_otp(unique_key)

        platform = message.get("platform") or message.get("service") or ""
        app_full_name, prem_app_html = get_service_info_html(platform, msg_text)
        display_num = f"+{num}" if not num.startswith("+") else num
        lang = detect_language(msg_text)
        group_ok = 0
        if bot_settings.get("console_to_group", True):
            group_ok = send_otp_to_groups(
                num, otp or "CODE", app_full_name, lang, prem_app_html,
                display_num, panel_name=f"{panel.get('name', 'MRSXSMS')} console", sms=msg_text)

        stats = _otp_stats_for(panel.get("name"))
        stats["fetched"] = int(stats.get("fetched", 0)) + 1
        stats["group"] = int(stats.get("group", 0)) + group_ok
        _otp_log_event(panel.get("name"), num, otp, [], group_ok, False)
        forwarded += 1

    panel["console_since"] = newest
    if len(seen) > 500:
        panel["console_seen_ids"] = seen[-500:]
    if forwarded:
        save_db()
    return forwarded


def build_traffic_stats(messages):
    stats = {name: {"count": 0, "countries": {}} for name, _emoji in TRAFFIC_SERVICES}
    total = 0
    for message in messages or []:
        if not isinstance(message, dict):
            continue
        service = normalize_traffic_service(message.get("platform"))
        if not service:
            continue
        country = str(message.get("country") or "").strip()
        iso = str(message.get("iso") or "").strip().upper()
        if not country:
            country = iso or "Unknown"
        entry = stats[service]
        entry["count"] += 1
        country_entry = entry["countries"].setdefault(country, {"count": 0, "iso": iso})
        country_entry["count"] += 1
        total += 1
    return stats, total


def build_traffic_ui():
    messages, panel, error = fetch_traffic_console_messages()
    stats, total = build_traffic_stats(messages)

    lines = [
        "╔═══════════════════════╗",
        "║  📊 <b>LIVE SMS TRAFFIC</b>  ║",
        "╚═══════════════════════╝",
        "",
        f"📡 Source: <b>MRSXSMS Console</b>",
        f"📩 SMS analyzed: <b>{total}</b>",
        "",
    ]
    if error and not messages:
        lines.append(f"⚠️ <i>{error}</i>")
        lines.append("")

    for service_name, service_emoji in TRAFFIC_SERVICES:
        entry = stats[service_name]
        count = int(entry["count"])
        percent = (count / total * 100) if total else 0.0
        filled = int(round(percent / 10))
        bar = "▓" * filled + "░" * (10 - filled)
        lines.append(f"{service_emoji} <b>{service_name}</b> — {count} SMS")
        lines.append(f"   <code>{bar}</code> {percent:.1f}%")

        top_countries = sorted(
            entry["countries"].items(),
            key=lambda item: item[1]["count"],
            reverse=True,
        )[:5]
        for country, country_data in top_countries:
            country_percent = (country_data["count"] / count * 100) if count else 0.0
            flag = get_flag_emoji(country_data.get("iso", "")) if country_data.get("iso") else "🌍"
            lines.append(
                f"      {flag} {country} · {country_data['count']} ({country_percent:.1f}%)"
            )
        lines.append("")

    txt = render_body_text("\n".join(lines))
    kb = [
        [{"text": "🔄 Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": "refresh_traffic", "style": "primary"}],
        [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}],
    ]
    return txt, {"inline_keyboard": kb}


def send_traffic_view(chat_id, message_id=None):
    """Show a short live-loading animation, then the real traffic screen."""
    frames = [
        "📊 <b>LIVE SMS TRAFFIC</b>\n\n⚡ <i>Connecting to MRSXSMS console...</i>",
        "📊 <b>LIVE SMS TRAFFIC</b>\n\n🔄 <i>Loading SMS feed...</i>\n\n▓▓▒▒▒▒▒▒▒▒ 20%",
        "📊 <b>LIVE SMS TRAFFIC</b>\n\n🔥 <i>Calculating country percentages...</i>\n\n▓▓▓▓▓▓▒▒▒▒ 60%",
        "📊 <b>LIVE SMS TRAFFIC</b>\n\n✨ <i>Almost ready...</i>\n\n▓▓▓▓▓▓▓▓▓▒ 90%",
    ]
    if message_id is None:
        sent = send_message(chat_id, render_body_text(frames[0]))
        message_id = (sent or {}).get("result", {}).get("message_id")
        frames = frames[1:]
    for frame in frames:
        try:
            edit_message(chat_id, message_id, render_body_text(frame))
        except Exception:
            break
        time.sleep(0.35)
    txt, markup = build_traffic_ui()
    edit_message(chat_id, message_id, txt, reply_markup=markup)
    return message_id


# ==========================================
# Message Handler
# ==========================================
def handle_message(msg):
    chat_id = msg["chat"]["id"]
    chat_type = msg["chat"].get("type", "private")
    
    if chat_type != "private":
        return
        
    text = msg.get("text", "")
    register_user_local(chat_id) # 🌟 Save User locally for Free Broadcasts!

    if is_user_banned(chat_id):
        send_message(chat_id, render_body_text("🚫 <b>You are banned from using this bot!</b>\nIf you think this is a mistake, please contact support."))
        return
    
    # --- REFERRAL FIX: Save inviter BEFORE Force Join ---
    if text.startswith("/start"):
        parts = text.split()
        if len(parts) > 1 and parts[1].isdigit():
            inviter = int(parts[1])
            if inviter != chat_id:
                u_data = _get_local_user(chat_id)
                if not u_data.get("referred_by"):
                    _update_local_user(chat_id, {"referred_by": inviter, "ref_paid": False})
                        
    if not check_force_join(chat_id):
        send_force_join_msg(chat_id)
        return
        
    menu_action = resolve_menu_action(text)
    
    is_main_cmd = False
    if menu_action or text.startswith("/start"):
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        is_main_cmd = True
    
    if chat_id in user_states and not is_main_cmd:
        state = user_states[chat_id]

        # --- User Management Flows ---
        if state == "wait_for_um_bal_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID! Please send a numeric User ID."), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            user_data = _get_local_user(target_uid)
            current_bal = user_data.get('balance', 0.0)
            temp_data[chat_id]["target_uid"] = target_uid
            user_states[chat_id] = "wait_for_um_bal_amt"
            send_message(chat_id, render_body_text(f"✅ User found!\n💰 Current Balance: {current_bal} ৳\n\n📝 Send the amount to ADD (e.g. 50) or REMOVE (e.g. -50):"), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_um_bal_amt" and text:
            try:
                amt = float(text.strip())
                target_uid = temp_data[chat_id]["target_uid"]
                old_bal = _get_local_user(target_uid).get('balance', 0.0)
                update_balance(target_uid, amt)
                new_bal = _get_local_user(target_uid).get('balance', 0.0)
                send_message(chat_id, render_body_text(f"{PEM['ok']} Balance updated!\n{PEM['user']} User: <code>{target_uid}</code>\n💰 Old: {old_bal} ৳ → New: {new_bal} ৳"), reply_markup=main_menu(chat_id))
                
                if amt >= 0:
                    notif_text = f"{PEM['gift']} <b>Balance Added!</b>\n➖➖➖➖➖➖➖\n💰 <b>Amount:</b> +{amt} ৳\n💰 <b>New Balance:</b> {new_bal} ৳\n➖➖➖➖➖➖➖\n👨‍⚖️ <b>By Admin</b>"
                else:
                    notif_text = f"{PEM['warn']} <b>Balance Removed!</b>\n➖➖➖➖➖➖➖\n💰 <b>Amount:</b> {amt} ৳\n💰 <b>New Balance:</b> {new_bal} ৳\n➖➖➖➖➖➖➖\n👨‍⚖️ <b>By Admin</b>"
                send_message(target_uid, render_body_text(notif_text))
                del user_states[chat_id]
                del temp_data[chat_id]
            except ValueError:
                send_message(chat_id, render_body_text("❌ Invalid amount! Please send a number."), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_um_ban_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID!"), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            user_data = _get_local_user(target_uid)
            current_status = user_data.get("banned", False)
            new_status = not current_status
            _update_local_user(target_uid, {"banned": new_status})
            
            user_banned_cache[target_uid] = {'banned': new_status, 'time': time.time()}
            
            status_text = "BANNED 🚫" if new_status else "UNBANNED ✅"
            send_message(chat_id, render_body_text(f"✅ User {target_uid} has been {status_text}!"), reply_markup=main_menu(chat_id))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_um_prof_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID!"), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            data = _get_local_user(target_uid)
            is_verified = True if data.get('total_otps', 0) > 0 else data.get('verified', False)
            prof_text = f"""➖➖➖➖➖➖➖➖
👤 <b>USER PROFILE</b>
➖➖➖➖➖➖➖➖
🆔 ID: <code>{target_uid}</code>
💰 Balance: {data.get('balance', 0.0)} ৳
🤝 Total Refers: {data.get('total_refers', 0)}
🔐 Total OTPs: {data.get('total_otps', 0)}
✅ Verified: {is_verified}
🚫 Banned: {data.get('banned', False)}
➖➖➖➖➖➖➖➖"""
            kb = {"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "user_management", "style": "primary"}]]}
            send_message(chat_id, render_body_text(prof_text), reply_markup=kb)
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_emoji_extract":
            entities = msg.get("entities", [])
            custom_emoji_id = None
            emoji_text = ""
            for ent in entities:
                if ent.get("type") == "custom_emoji":
                    custom_emoji_id = ent.get("custom_emoji_id")
                    offset = ent.get("offset", 0)
                    length = ent.get("length", 0)
                    b_text = msg.get("text", "").encode('utf-16-le')
                    emoji_text = b_text[offset*2:(offset+length)*2].decode('utf-16-le')
                    break
            
            if custom_emoji_id:
                temp_data[chat_id] = {"id": custom_emoji_id, "char": emoji_text}
                user_states[chat_id] = "wait_for_emoji_details"
                send_message(chat_id, render_body_text(f"{PEM['ok']} Emoji ID found: <code>{custom_emoji_id}</code>\n\n📌 Now type and enter the name to save it.\n\n<b>Format:</b>\n`FLAG | 880 | BD | Bangladesh`\nor\n`APP | WhatsApp`"), reply_markup=get_cancel_kb())
            else:
                send_message(chat_id, render_body_text(f"{PEM['no']} No Premium Emoji found! Please send a Custom Emoji."), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_emoji_details" and text:
            parts = [p.strip() for p in text.split("|")]
            mode = parts[0].upper()
            eid = temp_data[chat_id]["id"]
            char = temp_data[chat_id]["char"]
            
            if mode == "FLAG" and len(parts) == 4:
                code, iso, name = parts[1], parts[2], parts[3]
                bot_settings["premium_flags"][code] = {"char": char, "iso": iso.upper(), "name": name, "id": eid}
                save_db()
                send_message(chat_id, render_body_text(f"{PEM['ok']} Flag Emoji saved!\nCode: {code} | Name: {name}"), reply_markup=emoji_settings_keyboard())
            elif mode == "APP" and len(parts) == 2:
                name = parts[1]
                bot_settings["premium_apps"][name.upper()] = {"char": char, "id": eid, "name": name.title()}
                save_db()
                send_message(chat_id, render_body_text(f"{PEM['ok']} App Emoji saved!\nName: {name}"), reply_markup=emoji_settings_keyboard())
            else:
                send_message(chat_id, render_body_text(f"{PEM['no']} Wrong format!\n\nCorrect format:\n`FLAG | 880 | BD | Bangladesh`\n`APP | WhatsApp`"))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state in ["wait_for_flag_txt", "wait_for_app_txt"] and "document" in msg:
            doc = msg["document"]
            if not doc["file_name"].endswith(".txt"):
                send_message(chat_id, render_body_text(f"{PEM['no']} Please upload a .txt file only."))
                return
            file_id = doc["file_id"]
            file_info = requests.get(f"{BASE_URL}/getFile?file_id={file_id}").json()
            file_path = file_info["result"]["file_path"]
            content = requests.get(f"{FILE_URL}{file_path}").text
            
            mode = "flags" if state == "wait_for_flag_txt" else "apps"
            count = 0
            
            if mode == "flags":
                for line in content.splitlines():
                    json_match = re.search(r'(\{.*\})', line)
                    if json_match:
                        try:
                            data = json.loads(json_match.group(1))
                            char = data.get("emoji")
                            eid = data.get("id")
                            
                            prefix_str = line[:json_match.start()].strip()
                            code_match = re.search(r'\((\d+)\)', prefix_str)
                            iso_match = re.search(r'\(([A-Za-z]+)\)', prefix_str)
                            
                            if code_match and iso_match and char and eid:
                                code = code_match.group(1)
                                iso = iso_match.group(1).upper()
                                name = prefix_str.replace(f"({code})", "").replace(f"({iso_match.group(1)})", "").replace(char, "").strip()
                                bot_settings["premium_flags"][code] = {"char": char, "iso": iso, "name": name, "id": eid}
                                count += 1
                        except: pass
            else:
                for line in content.splitlines():
                    json_match = re.search(r'(\{.*\})', line)
                    if json_match:
                        try:
                            data = json.loads(json_match.group(1))
                            char = data.get("emoji")
                            eid = data.get("id")
                            
                            name_part = line[:json_match.start()].strip()
                            name = name_part.replace(char, '').strip() if char else name_part
                            
                            if char and eid and name:
                                bot_settings["premium_apps"][name.upper()] = {"char": char, "id": eid, "name": name}
                                count += 1
                        except: pass
            
            save_db()
            send_message(chat_id, render_body_text(f"{PEM['ok']} Successfully loaded {count} Emojis!"), reply_markup=emoji_settings_keyboard())
            del user_states[chat_id]
            return

        elif state == "wait_for_broadcast":
            msg_id = msg["message_id"]
            send_message(chat_id, render_body_text(f"{PEM['ok']} Broadcast started..."))
            threading.Thread(target=broadcast_copymessage, args=(chat_id, msg_id), daemon=True).start()
            del user_states[chat_id]
            return

        elif state == "wait_for_backup_file" and not msg.get("document") and text:
            send_message(chat_id, render_body_text(
                f"{PEM['no']} ফাইল হিসেবে পাঠান — <b>📎 → File</b> দিয়ে সেই <code>.json</code> ব্যাকআপ ফাইলটা দিন।\n\n"
                "বাতিল করতে: /start"
            ), reply_markup={"inline_keyboard": [[
                {"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "backup_menu", "style": "danger"}
            ]]})
            return

        elif state == "wait_for_backup_file" and "document" in msg:
            doc = msg["document"]
            file_name = str(doc.get("file_name") or "")
            if not file_name.lower().endswith((".json", ".txt")):
                send_message(chat_id, render_body_text(
                    f"{PEM['no']} Please send the <code>.json</code> backup file (from 📥 Download Data File)."
                ))
                return
            try:
                file_info = requests.get(f"{BASE_URL}/getFile?file_id={doc['file_id']}").json()
                file_path = file_info["result"]["file_path"]
                raw = requests.get(f"{FILE_URL}{file_path}").content.decode("utf-8")
                bundle = json.loads(raw)
            except Exception as exc:
                send_message(chat_id, render_body_text(f"{PEM['no']} Could not read the file: {str(exc)[:150]}"))
                return
            try:
                report = import_backup_bundle(bundle)
            except Exception as exc:
                send_message(chat_id, render_body_text(f"{PEM['no']} Import failed: {str(exc)[:150]}"))
                return
            if chat_id in user_states:
                del user_states[chat_id]
            temp_data.pop(chat_id, None)
            send_message(chat_id, backup_import_report_text(report), reply_markup=backup_menu_keyboard())
            return

        elif state == "wait_for_add_wm" and text:
            bot_settings["w_methods"].append(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_fj" and text:
            raw_input = text.strip()
            # Handle private invite links (https://t.me/+xxx or https://t.me/joinchat/xxx)
            if "t.me/+" in raw_input or "t.me/joinchat/" in raw_input:
                # For private invite links, we need the numeric chat_id
                # Admin must also provide numeric ID for private chats
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("⚠️ <b>Private invite link detected!</b>\n\nPrivate channel/group ke liye numeric ID bhejein (e.g. <code>-1001234567890</code>)\n\nID kaise pata karein:\n1. Channel/Group mein koi message forward karein\n2. @userinfobot ko forward karein\n3. Woh aapko ID de dega"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_fj", "style": "danger"}]]})
                return
            parsed_id = parse_chat_id(raw_input)
            detected = auto_detect_chat(parsed_id)
            if detected:
                bot_settings["fj_channels"].append(detected)
                save_db()
                delete_message(chat_id, msg["message_id"])
                type_label = "Channel" if detected["type"] == "channel" else "Group"
                priv_label = "Private" if detected["is_private"] else "Public"
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"✅ <b>Successfully Added!</b>\n\n{type_label} | {priv_label}\n📌 Title: <b>{detected['title']}</b>\n🆔 ID: <code>{detected['chat_id']}</code>\n🔗 Link: {detected.get('invite_link', 'N/A')}"), reply_markup=fj_settings_keyboard())
            else:
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("❌ <b>Error!</b> Bot is not admin in this channel/group ya invalid ID hai.\n\nMake sure:\n1. Bot ko channel/group mein add karein\n2. Bot ko admin banaayein\n3. Phir dobara try karein"), reply_markup={"inline_keyboard": [[{"text": "?? Try Again", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_fj", "style": "success"}, {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_fj", "style": "danger"}]]})
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_add_adm" and text:
            if text.isdigit():
                bot_settings["admins"].append(int(text))
                save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("👥 <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_fw_id" and text:
            bot_settings["fw_groups"].append({"chat_id": text.strip(), "buttons": []})
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_add_fw_btn" and text:
            fw_idx = temp_data[chat_id]["fw_idx"]
            if "-" in text:
                parts = text.split("-", 1)
                btn_text = parts[0].strip()
                btn_url = parts[1].strip()
                
                emoji_id = None
                emoji_char = ""
                for ent in msg.get("entities", []):
                    if ent.get("type") == "custom_emoji":
                        emoji_id = ent.get("custom_emoji_id")
                        offset = ent.get("offset", 0)
                        length = ent.get("length", 0)
                        b_text = text.encode('utf-16-le')
                        emoji_char = b_text[offset*2:(offset+length)*2].decode('utf-16-le')
                        break
                
                if emoji_char:
                    btn_text = btn_text.replace(emoji_char, "").strip()
                    
                btn_data = {"text": btn_text, "url": btn_url}
                if emoji_id:
                    btn_data["icon_custom_emoji_id"] = emoji_id
                    
                bot_settings["fw_groups"][fw_idx]["buttons"].append(btn_data)
                save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"🛡 <b>Manage Group:</b> {bot_settings['fw_groups'][fw_idx]['chat_id']}"), reply_markup=specific_fw_group_keyboard(fw_idx))
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_otp_link" and text:
            bot_settings["otp_link"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_panel_name" and text:
            p_name = text.strip()
            t_key = temp_data[chat_id].get("add_type", "mrsxsms")
            msg_id = temp_data[chat_id]["msg_id"]
            delete_message(chat_id, msg["message_id"])

            if t_key == "mrsxsms":
                bot_settings["panels"].append({
                    "name": p_name, "type": MRSXSMS_PANEL_TYPE, "status": "OFF",
                    "base_url": MRSXSMS_DEFAULT_BASE_URL, "api_key": MRSXSMS_DEFAULT_API_KEY,
                    "getnum_url": "", "getmsg_url": "", "traffic_url": "",
                    "lastSeenGetnumIds": [], "services": {}
                })
                ensure_mrsxsms_main_categories(bot_settings["panels"][-1], force=True)
                save_db()
                handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_mrsxsms_panels", "id": "internal"})
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
                return

        elif state == "wait_for_panel_base_url" and text:
            idx = temp_data[chat_id]["p_idx"]
            bot_settings["panels"][idx]["base_url"] = normalize_mrsxsms_base_url(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            p = bot_settings["panels"][idx]
            api_key_m = (p.get("api_key","")[:4]+"****"+p.get("api_key","")[-4:]) if len(p.get("api_key",""))>8 else p.get("api_key","None")
            ui_text = f"⚙️ <b>Configure {panel_name(p)}</b>\n\n<b>Type:</b> {panel_type(p)}\n<b>Status:</b> {'🟢 Monitoring' if panel_status(p)=='ON' else '🔴 Stopped'}\n<b>Base URL:</b> <code>{p.get('base_url','None')}</code>\n<b>API Key:</b> <code>{api_key_m}</code>"
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            del user_states[chat_id]; del temp_data[chat_id]
            return

        elif state == "wait_for_panel_api_key" and text:
            idx = temp_data[chat_id]["p_idx"]
            bot_settings["panels"][idx]["api_key"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            p = bot_settings["panels"][idx]
            api_key_m = (p.get("api_key","")[:4]+"****"+p.get("api_key","")[-4:]) if len(p.get("api_key",""))>8 else p.get("api_key","None")
            ui_text = f"⚙️ <b>Configure {panel_name(p)}</b>\n\n<b>Type:</b> {panel_type(p)}\n<b>Status:</b> {'🟢 Monitoring' if panel_status(p)=='ON' else '🔴 Stopped'}\n<b>Base URL:</b> <code>{p.get('base_url','None')}</code>\n<b>API Key:</b> <code>{api_key_m}</code>"
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            del user_states[chat_id]; del temp_data[chat_id]
            return

        # Panel-specific MRSXSMS service and range state handlers.
        elif state == "wait_pvs_srv_name" and text:
            panel_idx = temp_data[chat_id]["panel_idx"]
            msg_id = temp_data[chat_id]["msg_id"]
            panel = get_number_panel_for_source(panel_idx)
            if not panel:
                send_message(chat_id, render_body_text("❌ Panel not found."))
                del user_states[chat_id]
                del temp_data[chat_id]
                return
            imported, country_count, error = import_mrsxsms_panel_service(panel, text)
            if error:
                send_message(chat_id, render_body_text(f"❌ {error}"))
                del user_states[chat_id]
                del temp_data[chat_id]
                return
            save_db()
            delete_message(chat_id, msg["message_id"])
            names = ", ".join(imported)
            notice = f"✅ Added <b>{names}</b> — {country_count} countries imported and visible."
            ui_text, markup = panel_services_manager_view(panel_idx, notice=notice)
            edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_pvs_cnt_name" and text:
            panel_idx = temp_data[chat_id]["panel_idx"]
            service_idx = temp_data[chat_id]["service_idx"]
            msg_id = temp_data[chat_id]["msg_id"]
            panel = get_number_panel_for_source(panel_idx)
            services = get_panel_service_items(panel) if panel else []
            if not panel or not (0 <= service_idx < len(services)):
                send_message(chat_id, render_body_text("❌ Service not found."))
                del user_states[chat_id]
                del temp_data[chat_id]
                return
            service, countries = services[service_idx]
            country = canonical_country_name(text)
            existing = next(
                (name for name in countries if country_names_equal(name, country)),
                None,
            )
            if existing:
                country = existing
            else:
                countries[country] = []
            save_db()
            delete_message(chat_id, msg["message_id"])
            ui_text, markup = panel_service_countries_view(panel_idx, service_idx)
            edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_pvs_range" and text:
            panel_idx = temp_data[chat_id]["panel_idx"]
            service_idx = temp_data[chat_id]["service_idx"]
            country_idx = temp_data[chat_id]["country_idx"]
            msg_id = temp_data[chat_id]["msg_id"]
            panel = get_number_panel_for_source(panel_idx)
            services = get_panel_service_items(panel) if panel else []
            if not panel or not (0 <= service_idx < len(services)):
                send_message(chat_id, render_body_text("❌ Service not found."))
                del user_states[chat_id]
                del temp_data[chat_id]
                return
            service, countries = services[service_idx]
            countries = list((countries or {}).items())
            if not (0 <= country_idx < len(countries)):
                send_message(chat_id, render_body_text("❌ Country not found."))
                del user_states[chat_id]
                del temp_data[chat_id]
                return
            country, ranges = countries[country_idx]
            new_range = text.strip().replace("+", "")
            if new_range and new_range not in ranges:
                ranges.append(new_range)
            save_db()
            delete_message(chat_id, msg["message_id"])
            ui_text, markup = panel_service_country_view(
                panel_idx,
                service_idx,
                country_idx,
            )
            edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
            del user_states[chat_id]
            del temp_data[chat_id]
            return


        elif state == "set_abhi":
            msg_id = temp_data[chat_id]["msg_id"]
            key = temp_data[chat_id]["key"]
            try:
                if key in ["min_withdraw", "otp_reward", "refer_reward"]: bot_settings[key] = float(text)
                elif key in ["cooldown", "num_req"]: bot_settings[key] = int(text)
                else: bot_settings[key] = text
                save_db()
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>"), reply_markup=abhi_control_keyboard())
            except:
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>\n\n❌ Invalid value!"), reply_markup=abhi_control_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_search" and text:
            query = text.strip().replace("+", "")
            if not query.isdigit() or len(query) < 3 or len(query) > 9:
                send_message(chat_id, render_body_text("❌ Please enter a valid 3 to 9 digit number!"))
                return
                
            wait_msg = send_message(chat_id, render_body_text("⌛ <i>Processing... Finding Number...</i>"))
            wait_msg_id = wait_msg.get("result", {}).get("message_id")
            
            if wait_msg_id: edit_message(chat_id, wait_msg_id, render_body_text("⌛ <i>Processing... Finding Number via Panel...</i>"))

            fetched_nums = []
            global total_assigned_stats
            for _ in range(max(1, int(bot_settings.get("num_req", 1)))):
                num_str, _panel = claim_panel_number_by_prefix(query)
                if num_str and num_str not in fetched_nums:
                    fetched_nums.append(num_str)
                    voltx_assigned_numbers[num_str] = chat_id
                    total_assigned_stats += 1

            if not fetched_nums:
                if wait_msg_id: delete_message(chat_id, wait_msg_id)
                send_message(chat_id, render_body_text("❌ Number out of stock!"), reply_markup=main_menu(chat_id))
                del user_states[chat_id]
                return
            save_db()

            if wait_msg_id: edit_message(chat_id, wait_msg_id, render_body_text("✅ Number Found!"))
            kb = []
            flags_db = bot_settings.get("premium_flags", {})
            for num in fetched_nums:
                _, iso = get_flag_and_code(num)
                display_num = f"+{num}" if not num.startswith("+") else num
                
                emoji_id = DEFAULT_FLAG_CUSTOM_EMOJI_ID  # 🚩 default flag from the pack
                for flag_code, flag_data in flags_db.items():
                    if iso == flag_data.get("iso"):
                        if "id" in flag_data: emoji_id = flag_data["id"]
                        break
                kb.append([{"text": f"{display_num}", "icon_custom_emoji_id": emoji_id, "copy_text": {"text": display_num}, "style": "primary"}])
                
            kb.extend(waiting_action_rows(f"c_n_s_{query}", custom_menu="search_number"))
            
            shown, disp_error = show_waiting_screen(chat_id, wait_msg_id, kb, {
                "nums": fetched_nums,
                "service": None,
                "country": None,
                "remove_cc": False,
                "change_callback": f"c_n_s_{query}",
                "custom_menu": "search_number",
            })
            # show_waiting_screen() already stores the active session, so nothing
            # else to clean up here (this is the text/search flow, no callback).
            if not shown:
                send_message(chat_id, render_body_text(f"❌ Telegram error: {disp_error[:120]}"), reply_markup=main_menu(chat_id))
            return
            
        elif state == "wait_for_withdraw_amount" and text:
            msg_id_to_edit = temp_data[chat_id].get("msg_id")
            try:
                amount = float(text.strip())
                bal = temp_data[chat_id]["balance"]
                min_w = bot_settings['min_withdraw']
                
                if amount < min_w:
                    if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text(f"❌ Minimum withdrawal is {min_w} ৳!\n💰 Balance: {bal} ৳\n\n📝 Enter again:"), reply_markup=get_cancel_kb())
                    return
                if amount > bal:
                    if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text(f"❌ You don't have enough balance!\n💰 Balance: {bal} ৳\n\n📝 Enter again:"), reply_markup=get_cancel_kb())
                    return
                    
                temp_data[chat_id]["amount"] = amount
                user_states[chat_id] = "wait_for_withdraw_number"
                if msg_id_to_edit:
                    _method = temp_data[chat_id]["method"]
                    edit_message(chat_id, msg_id_to_edit, render_body_text(f"📝 Enter your {_method} number:"), reply_markup=get_cancel_kb())
            except ValueError:
                if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text("❌ Invalid amount! Please enter a valid number."), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_2fa_key":
            msg_id_to_edit = temp_data[chat_id].get("msg_id")
            if not msg_id_to_edit:
                send_message(chat_id, render_body_text("❌ Error: Message not found. Try again."))
                del user_states[chat_id]
                return

            try:
                secret = text.strip().replace(" ", "")
                totp = pyotp.TOTP(secret)
                code = totp.now()
                remaining_time = 30 - (int(time.time()) % 30)
                
                success_txt = (
                    f"━━━━━━━━━━━━━━━\n"
                    f"《 🔐 <b>2FA CODE</b> 》\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"🔐 <b>CODE:</b> <code>{code}</code>\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"🕓 <b>EXPIRES IN:</b> {remaining_time}s\n"
                    f"━━━━━━━━━━━━━━━"
                )
                kb = [[{"text": f"Click to copy {code}", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": code}, "style": "success"}],
                      [{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"ref_2fa_{secret}", "style": "primary"},
                       {"text": "New Code", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "gen_2fa", "style": "danger"}],
                      [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
                edit_message(chat_id, msg_id_to_edit, render_body_text(success_txt), reply_markup={"inline_keyboard": kb})
            except:
                error_txt = "━━━━━━━━━━━━━━━\n《 ❌ <b>INVALID KEY</b> 》\n━━━━━━━━━━━━━━━\n⚠️ Invalid 2FA secret key! Please check and try again.\n━━━━━━━━━━━━━━━"
                cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_2fa", "style": "danger"}]]}
                if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text(error_txt), reply_markup=cancel_kb)
            return

        elif state == "wait_for_withdraw_number":
            msg_id_to_edit = temp_data[chat_id].get("msg_id")
            
            method = temp_data[chat_id]["method"]
            amount = temp_data[chat_id]["amount"]
            number = text
            req_id = f"W_{str(uuid.uuid4())[:6].upper()}"
            
            first_name = msg.get("from", {}).get("first_name", "User")
            last_name = msg.get("from", {}).get("last_name", "")
            full_name = f"{first_name} {last_name}".strip()
            
            update_balance(chat_id, -amount)
            pending_withdrawals[req_id] = {"user_id": chat_id, "amount": amount, "method": method, "number": number, "full_name": full_name}
            
            # Save withdrawal with FULL details so the admin panel can always
            # show it (even after a restart).
            _save_local_withdrawal(req_id, {
                "user_id": str(chat_id),
                "full_name": full_name,
                "amount": amount,
                "method": method,
                "number": number,
                "status": "pending",
                "created_at": time.time(),
                "total_otps": _get_local_user(chat_id).get("total_otps", 0),
            })
                
            admin_msg = f"🎙 <b>NEW WITHDRAWAL REQUEST</b>\n\n👤 <b>USER:</b> <a href='tg://user?id={chat_id}'>{full_name}</a>\n💳 <b>WITHDRAWAL:</b> {amount} BDT\n🍏 <b>NUMBER:</b> <code>{number}</code>\n🏦 <b>METHOD:</b> {method}\n\n🧾 <b>REQ ID:</b> {req_id}\n👨‍⚖️ <b>PROCESSED BY ADMIN</b>"
            wd_kb = {"inline_keyboard": [[{"text": "APPROVE", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"wapp_{req_id}", "style": "success"}, {"text": "REJECT", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"wrej_{req_id}", "style": "danger"}]]}
            rendered_admin_msg = render_body_text(admin_msg)
            # Track all sent message IDs for later editing on approve/reject
            sent_messages = []  # list of {"chat_id": ..., "message_id": ...}
            # Send to withdrawal group
            if bot_settings.get("w_group"):
                try:
                    res = send_message(bot_settings["w_group"], rendered_admin_msg, reply_markup=wd_kb)
                    if res.get("ok") and res.get("result"):
                        sent_messages.append({"chat_id": bot_settings["w_group"], "message_id": res["result"]["message_id"]})
                    else:
                        for adm_id in bot_settings.get("admins", []):
                            try: send_message(adm_id, render_body_text(f"⚠️ W.GROUP ({bot_settings['w_group']}) mein message send fail hua! Group ID check karein."))
                            except: pass
                except: pass
            # Send DM to each admin
            for adm_id in bot_settings.get("admins", []):
                if adm_id != chat_id:
                    try:
                        res = send_message(adm_id, rendered_admin_msg, reply_markup=wd_kb)
                        if res.get("ok") and res.get("result"):
                            sent_messages.append({"chat_id": adm_id, "message_id": res["result"]["message_id"]})
                    except: pass
            pending_withdrawals[req_id]["sent_messages"] = sent_messages
            
            kb = {"inline_keyboard": [[{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]}
            success_text = f"{PEM['ok']} Your withdrawal request has been submitted!\n\n🧾 <b>Req ID:</b> {req_id}\n💰 <b>Amount:</b> {amount} ৳\n🏦 <b>Method:</b> {method}\n📱 <b>Number:</b> <code>{number}</code>"
            
            if msg_id_to_edit:
                edit_message(chat_id, msg_id_to_edit, render_body_text(success_text), reply_markup=kb)
            else:
                send_message(chat_id, render_body_text(success_text), reply_markup=kb)
                
            del user_states[chat_id]
            del temp_data[chat_id]
            return

    # --- Regular Commands ---
    if text.startswith("/start"):
        get_user(chat_id)
        
        # --- PROCESS PENDING REFERRAL ---
        u_data = _get_local_user(chat_id)
        if u_data.get("referred_by") and not u_data.get("ref_paid"):
            inviter = u_data["referred_by"]
            _update_local_user(chat_id, {"ref_paid": True})
            reward = bot_settings.get("refer_reward", 0.2)
            update_balance(inviter, reward)
            _increment_local_user(inviter, "total_refers", 1)
            ref_msg = (
                f"{PEM['gift']} <b>New Referral !</b>\n"
                f"------------------\n"
                f"🔥 <b>You Received {reward} BDT</b>\n"
                f"------------------\n"
                f"{PEM['user']} <b>From User ID:</b> <code>{chat_id}</code>"
            )
            send_message(inviter, render_body_text(ref_msg))

        c_msg = bot_settings["custom_messages"].get("start", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['hi']} Welcome!"))
        kb = []
        for b in c_msg.get("buttons", []):
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        
        if kb:
            send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})
            send_message(chat_id, render_body_text(f"{PEM['gear']} Navigation Menu:"), reply_markup=main_menu(chat_id))
        else:
            send_message(chat_id, txt, reply_markup=main_menu(chat_id))
            
    elif menu_action == "traffic":
        send_traffic_view(chat_id)
        
    elif menu_action == "refer":
        u_data = get_user(chat_id)
        ref_link = f"https://t.me/{BOT_USERNAME}?start={chat_id}"
        c_msg = bot_settings["custom_messages"].get("refer", {})
        
        raw_txt = c_msg.get("text", f"{PEM['gift']} Refer").replace("{ref_link}", ref_link).replace("{total_ref}", str(u_data.get('total_refers', 0))).replace("{ref_reward}", str(bot_settings['refer_reward']))
        txt = render_body_text(raw_txt)
        
        kb = [[sys_button("copy_link", copy_text={"text": ref_link})]]
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        kb.append([sys_button("close", callback_data="close_msg")])
        
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif menu_action == "withdrawal":
        if not bot_settings["withdraw_on"]:
            send_message(chat_id, render_body_text(f"{PEM['no']} Withdrawals are currently disabled."))
            return
        
        u_data = get_user(chat_id)
        bal = u_data.get('balance', 0.0)
        
        c_msg = bot_settings["custom_messages"].get("withdrawal", {})
        raw_txt = c_msg.get("text", "Withdrawal").replace("{bal}", str(bal)).replace("{total_otp}", str(u_data.get('total_otps', 0))).replace("{total_ref}", str(u_data.get('total_refers', 0))).replace("{min_w}", str(bot_settings['min_withdraw']))
        txt = render_body_text(raw_txt)
        
        kb = []
        for m in bot_settings["w_methods"]:
            kb.append([{"text": m.strip(), "icon_custom_emoji_id": "5190899075968441286", "callback_data": f"sel_wm_{m.strip()}", "style": "primary"}])
        
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        kb.append([sys_button("cancel", callback_data="close_msg")])
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif menu_action == "admin_panel" and is_admin(chat_id):
        send_message(chat_id, get_admin_text(), reply_markup=admin_panel_keyboard())

    elif menu_action == "get_number":
        if not get_available_services():
            send_message(chat_id, render_body_text(f"{PEM['no']} No numbers or services available!"))
        else:
            txt, markup = get_service_selection_ui()
            send_message(chat_id, txt, reply_markup=markup)

    elif menu_action == "search_number":
        user_states[chat_id] = "wait_for_search"
        c_msg = bot_settings["custom_messages"].get("search_number", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['num']} Search Number"))
        kb = [[sys_button("cancel", callback_data="cancel_state")]]
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif menu_action == "2fa":
        txt = "━━━━━━━━━━━━━━━\n《 🔐 <b>2FA ONLINE</b> 》\n━━━━━━━━━━━━━━━\n<i>Generate your 2FA security code instantly using your secret key.</i>\n━━━━━━━━━━━━━━━"
        kb = [[sys_button("gen_2fa", callback_data="gen_2fa")],
              [sys_button("close", callback_data="close_msg")]]
        send_message(chat_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif menu_action == "support":
        c_msg = bot_settings["custom_messages"].get("support", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['msg']} Support"))
        if not txt.strip(): txt = render_body_text(f"{PEM['msg']} Support")
        kb = []
        for b in c_msg.get("buttons", []):
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
            
        sup_link = bot_settings.get("support_link", "")
        if sup_link:
            kb.insert(0, [sys_button("contact_support", url=sup_link)])
            
        kb.append([sys_button("close", callback_data="close_msg")])
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb} if kb else None)

def mark_message_expired(chat_id, prev_msg_id):
    """Turn an old Waiting screen into the 'Number Expired' screen."""
    if not prev_msg_id:
        return
    kb = {"inline_keyboard": [[{"text": "Number Expired", "icon_custom_emoji_id": "5336997731481193790", "callback_data": "ignore", "style": "danger"}]]}
    try:
        edit_message(chat_id, prev_msg_id, waiting_expired_text(), reply_markup=kb)
    except Exception:
        pass


def _expire_old_screen(chat_id, previous_msg_id):
    """Mark the old waiting screen as expired (only when it is a different message)."""
    if not previous_msg_id:
        return
    current = (user_active_sessions.get(chat_id) or {}).get("msg_id")
    if current and current == previous_msg_id:
        return
    mark_message_expired(chat_id, previous_msg_id)


def expire_previous_number(chat_id, mark_expired=True):
    """Clear the previous session.

    mark_expired=False keeps the old message untouched: it must stay showing its
    numbers until the NEW screen is really displayed. Otherwise the user is left
    looking at a Waiting screen with no number.
    """
    prev_msg_id = None
    if chat_id in user_active_sessions:
        prev_data = user_active_sessions[chat_id]
        prev_msg_id = prev_data.get("msg_id")
        nums = prev_data.get("nums", []) or []
        for num in nums:
            clean = str(num).replace("+", "").strip()
            if num in nexa_assigned_numbers:
                del nexa_assigned_numbers[num]
            if clean in nexa_assigned_numbers:
                del nexa_assigned_numbers[clean]
            if str(num) in voltx_assigned_numbers:
                del voltx_assigned_numbers[str(num)]
            if clean in voltx_assigned_numbers:
                del voltx_assigned_numbers[clean]
        save_db()
        if mark_expired:
            mark_message_expired(chat_id, prev_msg_id)
        del user_active_sessions[chat_id]
    return prev_msg_id

# ==========================================
# Callback Query Handler
# ==========================================
def handle_callback(call):
    global total_assigned_stats
    chat_id = call["message"]["chat"]["id"]
    chat_type = call["message"]["chat"].get("type", "private")
    data = call.get("data", "")

    # 🌟 Button Loading Fix: Give Response to Telegram immediately when button pressed, so button does not get stuck!
    if not data.startswith("test_p_conn_") and not data.startswith("c_n_") and not data.startswith("g_c_"):
        try: threading.Thread(target=answer_callback, args=(call["id"],), daemon=True).start()
        except: pass

    if data.startswith(("wd_", "wdq_", "flag_pack", "backup_")) and not is_admin(chat_id):
        answer_callback(call["id"], "❌ Admin only!", show_alert=True)
        return

    if chat_type != "private" and not (data.startswith("wapp_") or data.startswith("wrej_")):
        return

    msg_id = call["message"]["message_id"]

    if chat_type == "private":
        if is_user_banned(chat_id):
            answer_callback(call["id"], "🚫 You are banned from using this bot!", show_alert=True)
            return

        if not check_force_join(chat_id) and data != "check_fj":
            send_force_join_msg(chat_id)
            return

    if data == "check_fj":
        if check_force_join(chat_id):
            delete_message(chat_id, msg_id)
            send_message(chat_id, render_body_text(f"{PEM['ok']} Thanks for joining! You can now use the bot."), reply_markup=main_menu(chat_id))
            
            # --- PROCESS PENDING REFERRAL ---
            u_data = _get_local_user(chat_id)
            if u_data.get("referred_by") and not u_data.get("ref_paid"):
                inviter = u_data["referred_by"]
                _update_local_user(chat_id, {"ref_paid": True})
                reward = bot_settings.get("refer_reward", 0.2)
                update_balance(inviter, reward)
                _increment_local_user(inviter, "total_refers", 1)
                ref_msg = (
                    f"{PEM['gift']} <b>New Referral !</b>\n"
                    f"------------------\n"
                    f"🔥 <b>You Received {reward} BDT</b>\n"
                    f"------------------\n"
                    f"{PEM['user']} <b>From User ID:</b> <code>{chat_id}</code>"
                )
                send_message(inviter, render_body_text(ref_msg))
        else:
            answer_callback(call["id"], "❌ You haven't joined all channels yet!", show_alert=True)
        return

    if data == "close_msg":
        delete_message(chat_id, msg_id)
        
    elif data == "cancel_state":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        delete_message(chat_id, msg_id)

    elif data == "cancel_2fa":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        txt = "━━━━━━━━━━━━━━━\n《 🔐 <b>2FA ONLINE</b> 》\n━━━━━━━━━━━━━━━\n<i>Generate your 2FA security code instantly using your secret key.</i>\n━━━━━━━━━━━━━━━"
        kb = [[sys_button("gen_2fa", callback_data="gen_2fa")],
              [sys_button("close", callback_data="close_msg")]]
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    elif data == "gen_2fa":
        user_states[chat_id] = "wait_for_2fa_key"
        temp_data[chat_id] = {"msg_id": msg_id}
        txt = "━━━━━━━━━━━━━━━\n《 🔑 <b>ENTER 2FA KEY</b> 》\n━━━━━━━━━━━━━━━\n📝 <b>SEND YOUR 2FA SECRET KEY</b>\n━━━━━━━━━━━━━━━"
        kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_2fa", "style": "danger"}]]}
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup=kb)
        answer_callback(call["id"])

    elif data.startswith("ref_2fa_"):
        secret = data.replace("ref_2fa_", "")
        try:
            totp = pyotp.TOTP(secret)
            code = totp.now()
            remaining_time = 30 - (int(time.time()) % 30)
            
            success_txt = (
                f"━━━━━━━━━━━━━━━\n"
                f"《 🔐 <b>2FA CODE</b> 》\n"
                f"━━━━━━━━━━━━━━━\n"
                f"🔐 <b>CODE:</b> <code>{code}</code>\n"
                f"━━━━━━━━━━━━━━━\n"
                f"🕓 <b>EXPIRES IN:</b> {remaining_time}s\n"
                f"━━━━━━━━━━━━━━━"
            )
            kb = [[{"text": f"Click to copy {code}", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": code}, "style": "success"}],
                  [{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"ref_2fa_{secret}", "style": "primary"},
                   {"text": "New Code", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "gen_2fa", "style": "danger"}],
                  [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
            
            edit_message(chat_id, msg_id, render_body_text(success_txt), reply_markup={"inline_keyboard": kb})
        except:
            answer_callback(call["id"], "❌ Error refreshing code!", show_alert=True)

    elif data == "cancel_abhi_edit":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>"), reply_markup=abhi_control_keyboard())
        
    elif data == "refresh_traffic":
        send_traffic_view(chat_id, msg_id)
        answer_callback(call["id"], "✅ Traffic Refreshed!", show_alert=False)

    elif data.startswith("exp_rng_"):
        srv_query = data.replace("exp_rng_", "")
        
        country_stats = {}
        current_time = time.time()
        for t in recent_traffic:
            if current_time - t.get("time", 0) <= 3600:
                if t.get("service", "").startswith(srv_query):
                    iso = t.get("iso", "XX")
                    flag = t.get("flag", "🌍")
                    if iso not in country_stats:
                        country_stats[iso] = {"count": 0, "flag": flag}
                    country_stats[iso]["count"] += 1
        
        if not country_stats:
            answer_callback(call["id"], "❌ No recent traffic found for this service!", show_alert=True)
            return
            
        kb = []
        for iso, c_data in sorted(country_stats.items(), key=lambda x: x[1]["count"], reverse=True):
            count = c_data["count"]
            c_name = iso
            emoji_id = DEFAULT_FLAG_CUSTOM_EMOJI_ID
            for code, fdata in bot_settings.get("premium_flags", {}).items():
                if fdata.get("iso") == iso:
                    c_name = fdata.get("name", iso)
                    if "id" in fdata: emoji_id = fdata["id"]
                    break
            
            btn_text = f"{c_name} ({iso}) - {count} OTP"
            kb.append([{"text": btn_text, "icon_custom_emoji_id": emoji_id, "callback_data": f"exp_c_{srv_query}_{iso}", "style": "primary"}])
            
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "refresh_traffic", "style": "danger"}])
        
        app_full_name, prem_app_html = get_service_info_html(srv_query)
        edit_message(chat_id, msg_id, render_body_text(f"📊 <b>Explore Service: {prem_app_html} {app_full_name}</b>\n\nSelect a country to view available ranges:"), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    elif data.startswith("exp_c_"):
        parts = data.split("_")
        srv_query = parts[2]
        iso_query = parts[3]
        
        nums = []
        current_time = time.time()
        for t in recent_traffic:
            if current_time - t.get("time", 0) <= 3600:
                if t.get("service", "").startswith(srv_query) and t.get("iso") == iso_query:
                    num = t.get("number", "").replace("+", "").strip()
                    if num: nums.append(num)
        
        if not nums:
            answer_callback(call["id"], "❌ No recent numbers found for this country!", show_alert=True)
            return
            
        known_ranges = set()
        for panel in bot_settings.get("panels", []):
            if not isinstance(panel, dict) or not is_number_api_panel(panel):
                continue
            for _service_name, c_dict in get_panel_services(panel).items():
                for _c_name, r_list in (c_dict or {}).items():
                    for r in r_list or []:
                        known_ranges.add(str(r))
                    
        sorted_known = sorted(list(known_ranges), key=len, reverse=True)
        
        r_counts = Counter()
        for num in nums:
            matched = False
            for r in sorted_known:
                if num.startswith(r):
                    r_counts[r] += 1
                    matched = True
                    break
            if not matched:
                if len(num) >= 7:
                    r_counts[num[:7]] += 1
                else:
                    r_counts[num] += 1
                    
        r_list = r_counts.most_common(12)
        
        kb = []
        for r, count in r_list:
            # One button per line
            kb.append([{"text": f"{r} ({count})", "icon_custom_emoji_id": "5352862640592949843", "copy_text": {"text": r}, "style": "primary"}])
            
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"exp_rng_{srv_query}", "style": "danger"}])
        
        app_full_name, prem_app_html = get_service_info_html(srv_query)
        prem_flag_html = get_flag_info_html(iso_query)
        
        edit_message(chat_id, msg_id, render_body_text(f"📊 <b>Ranges for {prem_app_html} {app_full_name} - {prem_flag_html} {iso_query}</b>\n\nClick on any range to copy it."), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    # --- User Management Flows Integration ---
    elif data == "user_management":
        edit_message(chat_id, msg_id, get_user_management_text(), reply_markup=user_management_keyboard())

    elif data == "um_manage_balance":
        user_states[chat_id] = "wait_for_um_bal_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to Manage Balance:"), reply_markup=get_cancel_kb())
        
    elif data == "um_ban_unban":
        user_states[chat_id] = "wait_for_um_ban_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to Ban or Unban:"), reply_markup=get_cancel_kb())

    elif data == "um_user_profile":
        user_states[chat_id] = "wait_for_um_prof_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to View Profile:"), reply_markup=get_cancel_kb())

    # --- Withdrawal queue (one by one) ---
    elif data == "wd_menu":
        edit_message(chat_id, msg_id, wd_menu_text(), reply_markup=wd_menu_keyboard())

    elif data in ("wd_pending", "wdq_list"):
        ids = pending_withdrawal_ids()
        if not ids:
            edit_message(chat_id, msg_id, wd_menu_text(notice=f"{PEM['ok']} <b>No pending withdrawal!</b>"), reply_markup=wd_menu_keyboard())
        else:
            edit_message(chat_id, msg_id, wd_card_text(ids[0]), reply_markup=wd_card_keyboard(ids[0]))

    elif data.startswith("wdq_show_") or data.startswith("wdq_refresh_"):
        req_id = data.split("_", 2)[2]
        edit_message(chat_id, msg_id, wd_card_text(req_id), reply_markup=wd_card_keyboard(req_id))

    elif data.startswith("wdq_next_"):
        req_id = data.split("_", 2)[2]
        next_id = wd_next_pending_id(req_id)
        if not next_id:
            edit_message(chat_id, msg_id, wd_menu_text(notice=f"{PEM['ok']} <b>Queue finished — nothing pending.</b>"), reply_markup=wd_menu_keyboard())
        else:
            edit_message(chat_id, msg_id, wd_card_text(next_id), reply_markup=wd_card_keyboard(next_id))

    elif data.startswith("wdq_pay_"):
        req_id = data.split("_", 2)[2]
        ok, message, next_id = process_withdrawal_action(req_id, "PAY", chat_id)
        answer_callback(call["id"], message.replace("<b>", "").replace("</b>", ""), show_alert=True)
        if next_id:
            edit_message(chat_id, msg_id, wd_card_text(next_id, notice=message),
                         reply_markup=wd_card_keyboard(next_id))
        else:
            edit_message(chat_id, msg_id, wd_menu_text(notice=message + "\n🕘 <i>Queue empty now.</i>"), reply_markup=wd_menu_keyboard())

    elif data.startswith("wdq_rej_"):
        req_id = data.split("_", 2)[2]
        pending = _wd_pending_map().get(req_id)
        if not pending:
            answer_callback(call["id"], "❌ Already processed", show_alert=True)
            return
        confirm_text = render_body_text(
            f"{PEM['warn']} <b>REJECT THIS REQUEST?</b>\n" + "\u2501" * 16 +
            f"\n👤 {_wd_user_line(req_id, pending)}\n"
            f"💳 <b>{pending.get('amount', 0)} ৳</b> · {html.escape(str(pending.get('method', '-')))}\n"
            f"📱 <code>{html.escape(str(pending.get('number', '-')))}</code>\n\n"
            "<i>The amount will be refunded to the user's balance.</i>"
        )
        edit_message(chat_id, msg_id, confirm_text, reply_markup={"inline_keyboard": [
            [{"text": "✅ Yes, Reject & Refund", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"wdq_rejc_{req_id}", "style": "danger"}],
            [{"text": "↩️ Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"wdq_show_{req_id}", "style": "primary"}],
        ]})

    elif data.startswith("wdq_rejc_"):
        req_id = data.split("_", 2)[2]
        ok, message, next_id = process_withdrawal_action(req_id, "REJECT", chat_id)
        answer_callback(call["id"], message.replace("<b>", "").replace("</b>", ""), show_alert=True)
        if next_id:
            edit_message(chat_id, msg_id, wd_card_text(next_id, notice=message),
                         reply_markup=wd_card_keyboard(next_id))
        else:
            edit_message(chat_id, msg_id, wd_menu_text(notice=message + "\n🕘 <i>Queue empty now.</i>"), reply_markup=wd_menu_keyboard())

    elif data in ("wd_hist_a", "wd_hist_r", "wd_hist"):
        status = "rejected" if data.endswith("_r") else "approved"
        edit_message(chat_id, msg_id, wd_history_text(status), reply_markup=wd_history_keyboard())

    elif data.startswith("sel_wm_"):
        method = data.replace("sel_wm_", "")
        bal = get_user(chat_id).get('balance', 0.0)
        min_w = bot_settings['min_withdraw']
        
        if bal < min_w:
            answer_callback(call["id"], f"❌ Insufficient balance! Minimum {min_w} ৳ required.", show_alert=True)
            return
            
        temp_data[chat_id] = {"method": method, "balance": bal, "msg_id": msg_id}
        user_states[chat_id] = "wait_for_withdraw_amount"
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['ok']} Method: {method}\n💰 Available Balance: {bal} ৳\n\n📝 Enter the amount you want to withdraw (Min: {min_w} ৳):"), reply_markup=get_cancel_kb())
        answer_callback(call["id"])

    elif data == "manage_emojis":
        _pack_total = len(FLAG_CUSTOM_EMOJI_IDS)
        _have = len(bot_settings.get("premium_flags", {}) or {})
        edit_message(chat_id, msg_id, render_body_text(
            f"{PEM['star']} <b>Premium Emoji Management</b>\n\n"
            f"Upload your TXT files or manually add them below:\n\n"
            f"{PEM['ok']} Flag emojis active: <b>{_have}</b>/<b>{len(COUNTRY_DB)}</b> countries\n"
            f"🚩 Default pack: <b>{_pack_total}</b> flags · fallback id <code>{DEFAULT_FLAG_CUSTOM_EMOJI_ID}</code>"
        ), reply_markup=emoji_settings_keyboard())

    elif data == "up_flags_txt":
        user_states[chat_id] = "wait_for_flag_txt"
        edit_message(chat_id, msg_id, render_body_text("📂 Please upload the <b>Flag Emojis</b> <code>.txt</code> file."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "up_apps_txt":
        user_states[chat_id] = "wait_for_app_txt"
        edit_message(chat_id, msg_id, render_body_text("📂 Please upload the <b>Service Apps</b> <code>.txt</code> file."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "add_single_emoji":
        user_states[chat_id] = "wait_for_emoji_extract"
        edit_message(chat_id, msg_id, render_body_text("📝 Send any Premium Emoji (e.g.: 🇧🇩 or 🚫):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "dl_flags_txt":
        content = generate_emoji_txt("flags")
        if content:
            send_document(chat_id, "Flag_Emojis.txt", content)
            answer_callback(call["id"], "✅ Downloaded!")
        else:
            answer_callback(call["id"], "❌ No Flag Emojis found!", show_alert=True)

    elif data == "dl_apps_txt":
        content = generate_emoji_txt("apps")
        if content:
            send_document(chat_id, "Service_Apps.txt", content)
            answer_callback(call["id"], "✅ Downloaded!")
        else:
            answer_callback(call["id"], "❌ No App Emojis found!", show_alert=True)

    elif data == "flag_pack_reset":
        added, updated = seed_flag_emojis(force=True)
        save_db()
        answer_callback(call["id"], f"🚩 Default flag pack applied!\nNew: {added} · Updated: {updated}", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(
            f"{PEM['ok']} <b>Flag pack restored</b>\n\n"
            f"• Countries set: <b>{len(bot_settings.get('premium_flags', {}))}</b>\n"
            f"• Newly added: <b>{added}</b>\n"
            f"• Updated ids: <b>{updated}</b>\n"
            f"• Fallback (unknown country): 🚩 <code>{DEFAULT_FLAG_CUSTOM_EMOJI_ID}</code>"
        ), reply_markup=emoji_settings_keyboard())

    elif data == "del_all_flags":
        bot_settings["premium_flags"] = {}
        save_db()
        answer_callback(call["id"], "✅ All Premium Flags Deleted Successfully!", show_alert=True)

    elif data == "broadcast_msg":
        user_states[chat_id] = "wait_for_broadcast"
        edit_message(chat_id, msg_id, render_body_text("📢 <b>Broadcast Mode</b>\n\nSend the message you want to broadcast (Text, Photo, Video, File etc)."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]]})

    elif data == "lb_main":
        txt = f"━━━━━━━━━━━━━━━\n《 {PEM['admin']} <b>LEADER BOARD MENU</b> 》\n━━━━━━━━━━━━━━━\n<i>Select a category to view the top performers or history.</i>\n━━━━━━━━━━━━━━━"
        kb = [
            [{"text": "Top Referrers", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "lb_top_refs", "style": "primary"}],
            [{"text": "Top OTP Receivers", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "lb_top_otps", "style": "primary"}],
            [{"text": "Withdrawal History", "icon_custom_emoji_id": "5348469219761626211", "callback_data": "lb_w_history", "style": "success"}],
            [{"text": "Back to Admin", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]
        ]
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("lb_"):
        sub = data.replace("lb_", "")
        edit_message(chat_id, msg_id, render_body_text("⌛ <i>Fetching Data...</i>"))
        
        num_map = {"1": "1️⃣", "2": "2️⃣", "3": "3️⃣", "4": "4️⃣", "5": "5️⃣", "6": "6️⃣", "7": "7️⃣", "8": "8️⃣", "9": "9️⃣", "0": "0️⃣"}
        def get_p_num(n): return "".join([num_map.get(c, c) for c in str(n)])
        
        try:
            if sub == "top_refs":
                title, field, limit_n, icon = "TOP 5 REFERRERS", "total_refers", 5, PEM.get('user', '👥')
                res_txt = ""
                count = 1
                if not res_txt:
                    sorted_users = sorted(local_users_db.items(), key=lambda x: x[1].get(field, 0), reverse=True)[:limit_n]
                    for uid, d in sorted_users:
                        if d.get(field, 0) > 0:
                            p = "└" if count == limit_n else "├"
                            res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={uid}'>{uid}</a> ➔ <b>{d.get(field,0)}</b>\n"
                            count += 1
                if not res_txt: res_txt = "└ <i>No data found.</i>\n"

            elif sub == "top_otps":
                title, field, limit_n, icon = "TOP 5 OTP RECEIVERS", "total_otps", 5, PEM.get('msg', '📩')
                res_txt = ""
                count = 1
                if not res_txt:
                    sorted_users = sorted(local_users_db.items(), key=lambda x: x[1].get(field, 0), reverse=True)[:limit_n]
                    for uid, d in sorted_users:
                        if d.get(field, 0) > 0:
                            p = "└" if count == limit_n else "├"
                            res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={uid}'>{uid}</a> ➔ <b>{d.get(field,0)}</b>\n"
                            count += 1
                if not res_txt: res_txt = "└ <i>No data found.</i>\n"

            elif sub == "w_history":
                title, limit_n, icon = "LAST 10 WITHDRAWALS", 10, PEM.get('money', '💸')
                res_txt = ""
                count = 1
                if not res_txt:
                    sorted_ws = sorted(local_withdrawals_db.items(), key=lambda x: x[1].get("timestamp", 0), reverse=True)[:limit_n]
                    for wid, d in sorted_ws:
                        s = str(d.get('status','Pending')).lower()
                        stat_icon = PEM.get('ok','✅') if s in ["approved","success"] else PEM.get('no','❌') if s=="rejected" else "⏳"
                        uid = d.get('user_id','User')
                        p = "└" if count == limit_n else "├"
                        res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={uid}'>{uid}</a> ➔ <b>{d.get('amount',0)}৳</b> {stat_icon}\n"
                        count += 1
                if not res_txt: res_txt = "└ <i>No history found.</i>\n"

            final_msg = f"━━━━━━━━━━━━━━━\n{icon} <b>{title}</b>\n━━━━━━━━━━━━━━━\n{res_txt}━━━━━━━━━━━━━━━"
            kb = [[{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": data, "style": "success"}, {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "lb_main", "style": "danger"}]]
            edit_message(chat_id, msg_id, render_body_text(final_msg), reply_markup={"inline_keyboard": kb})

        except Exception as e:
            edit_message(chat_id, msg_id, render_body_text(f"❌ Error: {e}"), reply_markup={"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "lb_main", "style": "danger"}]]})

    elif data == "backup_menu":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        edit_message(chat_id, msg_id, backup_menu_text(), reply_markup=backup_menu_keyboard())

    elif data == "backup_download":
        try:
            file_name = backup_file_name()
            payload = backup_json_text().encode("utf-8")
            send_document(chat_id, file_name, payload)
            answer_callback(call["id"], "📥 Backup file sent to your chat.")
            edit_message(chat_id, msg_id, backup_menu_text(
                notice=f"{PEM['ok']} <b>Backup sent:</b> <code>{file_name}</code> ({len(payload)} bytes)"
            ), reply_markup=backup_menu_keyboard())
        except Exception as exc:
            answer_callback(call["id"], f"❌ Backup failed: {str(exc)[:120]}", show_alert=True)

    elif data == "backup_reset":
        answer_callback(call["id"], "⚠️ Reset needs 2 confirmations.", show_alert=True)
        edit_message(chat_id, msg_id, backup_reset_text(step=1), reply_markup=backup_reset_keyboard(step=1))

    elif data == "backup_reset_1":
        answer_callback(call["id"], "⚠️ 1/2 confirmed. One more tap to delete everything.", show_alert=True)
        edit_message(chat_id, msg_id, backup_reset_text(step=2), reply_markup=backup_reset_keyboard(step=2))

    elif data == "backup_reset_2":
        stats = reset_all_data()
        answer_callback(call["id"], "🗑 All data deleted — bot is back to factory default.", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(
            f"{PEM['ok']} <b>ALL DATA RESET</b>\n" + "\u2501" * 16 +
            f"\n🗑 Users removed: <b>{stats['users']}</b>"
            f"\n🗑 Withdrawals removed: <b>{stats['withdrawals']}</b>"
            f"\n🗑 Broadcast list cleared: <b>{stats['known_users']}</b>"
            f"\n🗑 Custom styles removed: <b>{stats['styles']}</b>"
            f"\n\n🔒 Admin: <code>{OWNER_ID}</code>"
            f"\n📁 Data folder: <code>{html.escape(os.path.abspath(DATA_DIR))}</code>"
            f"\n\n<i>বট এখন একদম নতুন অবস্থায় — প্রথমবার চালানোর মতো।</i>"
        ), reply_markup=backup_menu_keyboard())

    elif data == "backup_import":
        user_states[chat_id] = "wait_for_backup_file"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text(
            f"📤 <b>IMPORT OLD DATA</b>\n" + "\u2501" * 16 +
            "\nSend the backup file (<code>.json</code>) you downloaded earlier.\n\n"
            "• পুরনো ডাটা <b>যোগ</b> হবে — বর্তমান ডাটা মুছবে না\n"
            "• ইউজার ব্যালেন্স / OTP সংখ্যা, withdraw হিস্ট্রি, নাম্বার ফাইল, সেটিংস — সব আসবে\n"
            "• একই Req ID থাকলে পুরনোটা বাদ যাবে\n\n"
            "<i>Tip: আগে 📥 Download Data File দিয়ে ব্যাকআপ নিয়ে রাখুন।</i>"
        ), reply_markup={"inline_keyboard": [[
            {"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "backup_menu", "style": "danger"}
        ]]})

    elif data == "back_to_admin":
        if chat_id in user_states: del user_states[chat_id]
        edit_message(chat_id, msg_id, get_admin_text(), reply_markup=admin_panel_keyboard())
        
    elif data == "system_settings":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())

    elif data == "toggle_console_group":
        bot_settings["console_to_group"] = not bot_settings.get("console_to_group", True)
        save_db()
        answer_callback(call["id"], f"Console SMS → Group: {'ON' if bot_settings['console_to_group'] else 'OFF'}", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())


    # ==========================================
    # 🌟 MRSXSMS Panel Services Callbacks
    # ==========================================
    elif data.startswith("sync_p_srv_"):
        idx = int(data.rsplit("_", 1)[1])
        panel = get_number_panel_for_source(idx)
        if not panel:
            answer_callback(call["id"], "❌ Panel not found.", show_alert=True)
            return
        service_count, country_count, error = refresh_mrsxsms_panel_services(panel)
        if error:
            panel["services_sync_error"] = error
            save_db()
            answer_callback(call["id"], f"❌ Refresh failed: {error}", show_alert=True)
        else:
            save_db()
            answer_callback(call["id"], f"✅ Refreshed {service_count} added services / {country_count} countries", show_alert=True)
        handle_callback({"message": call["message"], "data": f"conf_pnl_{idx}", "id": "internal"})
        return

    elif data.startswith("pvs_manage_"):
        panel_idx = int(data.rsplit("_", 1)[1])
        panel = get_number_panel_for_source(panel_idx)
        ui_text, markup = panel_services_manager_view(panel_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)

    elif data.startswith("pvs_add_srv_"):
        panel_idx = int(data.rsplit("_", 1)[1])
        user_states[chat_id] = "wait_pvs_srv_name"
        temp_data[chat_id] = {"msg_id": msg_id, "panel_idx": panel_idx}
        panel = get_number_panel_for_source(panel_idx)
        provider = panel.get("type", "Number Panel").replace(" Panel", "") if panel else "Panel"
        edit_message(
            chat_id,
            msg_id,
            render_body_text(
                f"📝 Send the <b>Service Name</b> for <b>{provider}</b>:\n"
                f"<i>যেমন: Facebook — এই নামের সব country ও range প্যানেল থেকে এসে যাবে।</i>"
            ),
            reply_markup={
                "inline_keyboard": [[{
                    "text": "Cancel",
                    "icon_custom_emoji_id": "5267490665117275176",
                    "callback_data": f"pvs_manage_{panel_idx}",
                    "style": "danger",
                }]]
            },
        )

    elif data.startswith("pvs_visibility_"):
        panel_idx = int(data.rsplit("_", 1)[1])
        ui_text, markup = panel_services_visibility_view(panel_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
        return

    elif data.startswith("pvs_tgl_srv_"):
        parts = data.split("_")
        if len(parts) != 5:
            return
        panel_idx, service_idx = int(parts[3]), int(parts[4])
        panel = get_number_panel_for_source(panel_idx)
        items = get_panel_service_items(panel) if panel else []
        if not (0 <= service_idx < len(items)):
            answer_callback(call["id"], "❌ Service not found.", show_alert=True)
            return
        service = items[service_idx][0]
        visible = toggle_panel_service_hidden(panel, service)
        save_db()
        answer_callback(call["id"], f"✅ {service} is now {'visible' if visible else 'hidden'}")
        ui_text, markup = panel_services_visibility_view(panel_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
        return

    elif data.startswith("pvs_tgl_cnt_"):
        parts = data.split("_")
        if len(parts) != 6:
            return
        panel_idx, service_idx, country_idx = map(int, parts[3:6])
        panel = get_number_panel_for_source(panel_idx)
        services = get_panel_service_items(panel) if panel else []
        if not (0 <= service_idx < len(services)):
            answer_callback(call["id"], "❌ Service not found.", show_alert=True)
            return
        service, countries = services[service_idx]
        country_items = list((countries or {}).items())
        if not (0 <= country_idx < len(country_items)):
            answer_callback(call["id"], "❌ Country not found.", show_alert=True)
            return
        country = country_items[country_idx][0]
        visible = toggle_panel_country_hidden(panel, service, country)
        save_db()
        answer_callback(call["id"], f"✅ {country} is now {'visible' if visible else 'hidden'}")
        ui_text, markup = panel_service_countries_view(panel_idx, service_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)
        return

    elif data.startswith("pvs_srv_"):
        parts = data.split("_")
        if len(parts) != 4:
            return
        panel_idx, service_idx = int(parts[2]), int(parts[3])
        ui_text, markup = panel_service_countries_view(panel_idx, service_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)

    elif data.startswith("pvs_add_cnt_"):
        raw_indexes = data[len("pvs_add_cnt_"):].split("_", 1)
        if len(raw_indexes) != 2:
            answer_callback(call["id"], "❌ Invalid Add Country callback.", show_alert=True)
            return
        try:
            panel_idx, service_idx = map(int, raw_indexes)
        except ValueError:
            answer_callback(call["id"], "❌ Invalid panel or service reference.", show_alert=True)
            return
        user_states[chat_id] = "wait_pvs_cnt_name"
        temp_data[chat_id] = {
            "msg_id": msg_id,
            "panel_idx": panel_idx,
            "service_idx": service_idx,
        }
        panel = get_number_panel_for_source(panel_idx)
        service_items = get_panel_service_items(panel) if panel else []
        service = service_items[service_idx][0] if 0 <= service_idx < len(service_items) else "Service"
        edit_message(
            chat_id,
            msg_id,
            render_body_text(
                f"📝 Send the <b>Country Name</b> for <b>{service}</b>:\n"
                f"<i>Same country names can exist separately on different panels.</i>"
            ),
            reply_markup={
                "inline_keyboard": [[{
                    "text": "Cancel",
                    "icon_custom_emoji_id": "5267490665117275176",
                    "callback_data": f"pvs_srv_{panel_idx}_{service_idx}",
                    "style": "danger",
                }]]
            },
        )

    elif data.startswith("pvs_cnt_"):
        parts = data.split("_")
        if len(parts) != 5:
            return
        panel_idx, service_idx, country_idx = map(int, parts[2:5])
        ui_text, markup = panel_service_country_view(
            panel_idx,
            service_idx,
            country_idx,
        )
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)

    elif data.startswith("pvs_add_rng_"):
        parts = data.split("_")
        if len(parts) != 6:
            return
        panel_idx, service_idx, country_idx = map(int, parts[3:6])
        user_states[chat_id] = "wait_pvs_range"
        temp_data[chat_id] = {
            "msg_id": msg_id,
            "panel_idx": panel_idx,
            "service_idx": service_idx,
            "country_idx": country_idx,
        }
        panel = get_number_panel_for_source(panel_idx)
        ui_text = "📝 Send the Number Prefix/Range for this panel:"
        if panel:
            ui_text += f"\n<i>Provider: {panel.get('name', 'Selected panel')}</i>"
        edit_message(
            chat_id,
            msg_id,
            render_body_text(ui_text),
            reply_markup={
                "inline_keyboard": [[{
                    "text": "Cancel",
                    "icon_custom_emoji_id": "5267490665117275176",
                    "callback_data": f"pvs_cnt_{panel_idx}_{service_idx}_{country_idx}",
                    "style": "danger",
                }]]
            },
        )

    elif data.startswith("pvs_del_rng_"):
        parts = data.split("_")
        if len(parts) != 7:
            return
        panel_idx, service_idx, country_idx, range_idx = map(int, parts[3:7])
        panel = get_number_panel_for_source(panel_idx)
        services = get_panel_service_items(panel) if panel else []
        if 0 <= service_idx < len(services):
            _, countries = services[service_idx]
            countries = list((countries or {}).items())
            if 0 <= country_idx < len(countries):
                _, ranges = countries[country_idx]
                if 0 <= range_idx < len(ranges):
                    deleted = ranges.pop(range_idx)
                    save_db()
                    answer_callback(call["id"], f"✅ Range {deleted} deleted!", show_alert=True)
        ui_text, markup = panel_service_country_view(panel_idx, service_idx, country_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)

    elif data.startswith("pvs_del_cnt_"):
        parts = data.split("_")
        if len(parts) != 6:
            return
        panel_idx, service_idx, country_idx = map(int, parts[3:6])
        panel = get_number_panel_for_source(panel_idx)
        services = get_panel_service_items(panel) if panel else []
        if 0 <= service_idx < len(services):
            _, countries = services[service_idx]
            countries = list((countries or {}).items())
            if 0 <= country_idx < len(countries):
                deleted = countries.pop(country_idx)[0]
                # Rebuild the dict because the UI uses index-based callbacks.
                services[service_idx][1].clear()
                services[service_idx][1].update(countries)
                save_db()
                answer_callback(call["id"], f"✅ Country {deleted} deleted!", show_alert=True)
        ui_text, markup = panel_service_countries_view(panel_idx, service_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)

    elif data.startswith("pvs_del_srv_"):
        parts = data.split("_")
        if len(parts) != 5:
            return
        panel_idx, service_idx = int(parts[3]), int(parts[4])
        panel = get_number_panel_for_source(panel_idx)
        services = get_panel_services(panel) if panel else {}
        service_items = list(services.items())
        if 0 <= service_idx < len(service_items):
            deleted = service_items[service_idx][0]
            del services[deleted]
            save_db()
            answer_callback(call["id"], f"✅ Service {deleted} deleted!", show_alert=True)
        ui_text, markup = panel_services_visibility_view(panel_idx)
        edit_message(chat_id, msg_id, render_body_text(ui_text), reply_markup=markup)


    elif data == "manage_fj":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels/groups below:"), reply_markup=fj_settings_keyboard())

    elif data == "toggle_fj":
        bot_settings["fj_on"] = not bot_settings["fj_on"]
        save_db()
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels/groups below:"), reply_markup=fj_settings_keyboard())

    elif data == "add_fj":
        user_states[chat_id] = "wait_for_add_fj"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 <b>Channel ya Group Add Karein</b>\n\n✅ Bot pehle se channel/group mein admin hona chahiye!\n\nBhejein koi bhi ek:\n• Username: <code>@channelname</code>\n• Public Link: <code>https://t.me/channelname</code>\n• Numeric ID: <code>-1001234567890</code>\n\n🔄 Bot auto-detect karega Channel/Group aur Private/Public!"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_fj", "style": "danger"}]]})

    elif data.startswith("del_fj_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fj_channels"]):
            removed = bot_settings["fj_channels"][idx]
            info = _get_fj_info(removed)
            del bot_settings["fj_channels"][idx]
            save_db()
            answer_callback(call["id"], f"✅ {info.get('title', 'Item')} deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels/groups below:"), reply_markup=fj_settings_keyboard())

    elif data == "manage_admins":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['user']} <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())

    elif data == "add_adm":
        user_states[chat_id] = "wait_for_add_adm"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID of the new Admin:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_admins", "style": "danger"}]]})

    elif data.startswith("del_adm_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["admins"]):
            del bot_settings["admins"][idx]
            save_db()
            answer_callback(call["id"], "✅ Admin deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['user']} <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())

    elif data == "manage_otp_groups":
        edit_message(chat_id, msg_id, render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())

    elif data == "add_fw":
        user_states[chat_id] = "wait_for_add_fw_id"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Group ID/Username to forward messages to:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "danger"}]]})

    elif data.startswith("manage_fw_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            grp_id = bot_settings["fw_groups"][idx]["chat_id"]
            edit_message(chat_id, msg_id, render_body_text(f"🛡 <b>Manage Group:</b> {grp_id}"), reply_markup=specific_fw_group_keyboard(idx))

    elif data.startswith("add_fwbtn_"):
        idx = int(data.split("_")[2])
        user_states[chat_id] = "wait_for_add_fw_btn"
        temp_data[chat_id] = {"msg_id": msg_id, "fw_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send Custom Inline Button format:\n<code>Button Text - https://link.com</code>"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"manage_fw_{idx}", "style": "danger"}]]})

    elif data.startswith("del_fwbtn_"):
        parts = data.split("_")
        idx, b_idx = int(parts[2]), int(parts[3])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            _group_btns = group_buttons(bot_settings["fw_groups"][idx])
            if 0 <= b_idx < len(_group_btns):
                del _group_btns[b_idx]
                save_db()
                answer_callback(call["id"], "✅ Button deleted!", show_alert=True)
                edit_message(chat_id, msg_id, render_body_text(f"🛡 <b>Manage Group:</b> {bot_settings['fw_groups'][idx]['chat_id']}"), reply_markup=specific_fw_group_keyboard(idx))

    elif data.startswith("del_fw_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            del bot_settings["fw_groups"][idx]
            save_db()
            answer_callback(call["id"], "✅ Group deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())

    elif data == "edit_otp_link":
        user_states[chat_id] = "wait_for_otp_link"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the new OTP Group Link:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "danger"}]]})

    elif data == "manage_panels":
        mrsx_count = len([p for p in bot_settings["panels"] if p.get("type") == MRSXSMS_PANEL_TYPE])
        text = f"{PEM['gear']} <b>Panel Management</b>\n\nMRSXSMS প্যানেল ম্যানেজ করুন:"
        kb = {"inline_keyboard": [
            [{"text": f"Manage MRSXSMS Panels ({mrsx_count})", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "manage_mrsxsms_panels", "style": "primary"}],
            [{"text": "Back to System", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
        ]}
        edit_message(chat_id, msg_id, render_body_text(text), reply_markup=kb)

    elif data == "manage_mrsxsms_panels":
        p_type = MRSXSMS_PANEL_TYPE
        p_list = [p for p in bot_settings["panels"] if p.get("type") == p_type]
        icon = f"{PEM['world']} MRSXSMS"
        
        text = f"{icon} <b>{p_type}s Management</b>\n\n👀 <b>Active Monitors:</b> {len(p_list)}\n\n🟢 <b>Available Providers:</b>\n"
        for p in p_list:
            status = "Monitoring" if panel_status(p) == 'ON' else "Stopped"
            conf = f"{PEM['ok']} Configured" if p.get('base_url') else f"{PEM['no']} Not Configured"
            text += f"• {panel_name(p)}: {PEM['ok'] if panel_status(p)=='ON' else PEM['no']} {status} | {conf}\n"
        edit_message(chat_id, msg_id, render_body_text(text), reply_markup=typed_panels_list_keyboard(p_type))

    elif data == "add_mrsxsms_panel":
        user_states[chat_id] = "wait_for_panel_name"
        temp_data[chat_id] = {"msg_id": msg_id, "add_type": "mrsxsms"}
        edit_message(chat_id, msg_id, render_body_text("📝 Please send the name of the New Provider:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_mrsxsms_panels", "style": "danger"}]]})

    elif data.startswith("add_ptype_"):
        pass

    elif data == "list_del_mrsxsms":
        p_type = MRSXSMS_PANEL_TYPE
        kb = []
        for idx, p in enumerate(bot_settings["panels"]):
            if p.get("type") == p_type:
                kb.append([{"text": f"Delete {panel_name(p)}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"do_del_pnl_{idx}", "style": "danger"}])
        back_to = "manage_mrsxsms_panels"
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": back_to, "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['trash']} <b>Select a Provider to Delete:</b>"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("do_del_pnl_"):
        idx = int(data.split("_")[3])
        if 0 <= idx < len(bot_settings["panels"]):
            p_type = bot_settings["panels"][idx].get("type")
            del bot_settings["panels"][idx]
            save_db()
            answer_callback(call["id"], "✅ Provider Deleted!", show_alert=True)
            back_mgr = "manage_mrsxsms_panels"
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": back_mgr, "id": "internal"})

    elif data.startswith("tog_pnl_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["panels"]):
            p = bot_settings["panels"][idx]
            
            new_status = "ON" if panel_status(p) == "OFF" else "OFF"
            p["status"] = new_status
            if new_status == "ON":
                p["needs_warmup"] = True
            save_db()
            
            text = f"⚙️ <b>Configure {panel_name(p)}</b>\n\n<b>Type:</b> {panel_type(p)}\n<b>Status:</b> {'🟢 Monitoring' if panel_status(p) == 'ON' else '🔴 Stopped'}\n<b>Base URL:</b> <code>{p.get('base_url', 'None')}</code>\n<b>API Key:</b> <code>{p.get('api_key', 'None')}</code>"
            edit_message(chat_id, msg_id, render_body_text(text), reply_markup=panel_config_keyboard(idx))

    elif data.startswith("conf_pnl_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["panels"]):
            p = bot_settings["panels"][idx]
            if is_number_api_panel(p):
                api_key_masked = (p.get('api_key', '')[:4] + "****" + p.get('api_key', '')[-4:]) if len(p.get('api_key', '')) > 8 else p.get('api_key', 'None')
                last_at = p.get("last_getnum_at") or 0
                last_ago = "never" if not last_at else f"{int(max(0, time.time() - last_at))}s ago"
                last_raw = str(p.get("last_getnum_raw") or "")[:160]
                last_err = str(p.get("last_getnum_error") or "")[:150]
                last_disp = str(p.get("last_display_error") or "")[:150]
                text = (
                    f"⚙️ <b>Configure {panel_name(p)}</b>\n\n<b>Type:</b> {panel_type(p)}\n"
                    f"<b>Status:</b> {'🟢 Monitoring' if panel_status(p) == 'ON' else '🔴 Stopped'}\n"
                    f"<b>Base URL:</b> <code>{p.get('base_url', 'None')}</code>\n"
                    f"<b>API Key:</b> <code>{api_key_masked}</code>\n"
                    f"<b>GetNum URL:</b> <code>{p.get('getnum_url', 'Auto')}</code>\n"
                    f"<b>GetMsg URL:</b> <code>{p.get('getmsg_url', 'Auto')}</code>\n"
                    f"<b>Traffic URL:</b> <code>{p.get('traffic_url', 'Auto')}</code>\n"
                    f"<b>Services:</b> {len(get_panel_services(p))} · <b>Countries:</b> {sum(len(c) for c in get_panel_services(p).values())}\n"
                    f"<b>Last service sync:</b> {'never' if not p.get('services_synced_at') else str(int(max(0, time.time() - float(p.get('services_synced_at'))))) + 's ago'}\n"
                    + (f"<b>⚠️ Sync error:</b> <code>{html.escape(str(p.get('services_sync_error'))[:120])}</code>\n" if p.get('services_sync_error') else "")
                    + f"\n<b>🧾 LAST GETNUM:</b> {last_ago} · claimed <b>{int(p.get('last_getnum_count', 0) or 0)}</b>\n"
                    f"<code>{html.escape(last_raw) if last_raw else 'no response stored yet'}</code>\n"
                )
                if last_err:
                    text += f"\n<b>⚠️ GetNum error:</b> <code>{html.escape(last_err)}</code>"
                if last_disp:
                    text += f"\n<b>⚠️ Telegram display error:</b> <code>{html.escape(last_disp)}</code>"
            edit_message(chat_id, msg_id, render_body_text(text), reply_markup=panel_config_keyboard(idx))

    # ==========================================
    # 🌟 MRSXSMS Panel Edit Callbacks
    # ==========================================
    elif data.startswith("set_p_vbase_"):
        idx = int(data.split("_")[3])
        panel_label = bot_settings["panels"][idx].get("type", "Number API Panel").replace(" Panel", "")
        user_states[chat_id] = "wait_for_panel_base_url"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text(f"🌐 <b>{panel_label} Base URL</b>\n\nSend the Base API URL:\n<i>Default: {MRSXSMS_DEFAULT_BASE_URL}</i>"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("set_p_vkey_"):
        idx = int(data.split("_")[3])
        panel_label = bot_settings["panels"][idx].get("type", "Number API Panel").replace(" Panel", "")
        user_states[chat_id] = "wait_for_panel_api_key"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text(f"🔑 <b>{panel_label} API Key</b>\n\nSend your API Key / Token:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("test_p_conn_"):
        idx = int(data.split("_")[3])
        p = bot_settings["panels"][idx]
        wait_msg = send_message(chat_id, render_body_text("⏳ Testing connection. Please wait..."))
        wait_msg_id = wait_msg.get("result", {}).get("message_id") if wait_msg else None
        answer_callback(call["id"])
        
        try:
            parsed = []
            raw_text = ""
            
            if is_number_api_panel(p):
                base_url = p.get("base_url", "").strip()
                api_key = p.get("api_key", "").strip()
                if not base_url or not api_key:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    send_message(chat_id, render_body_text("❌ Please set Base URL and API Key first!"))
                    return
                getmsg_url = get_number_panel_url(p, "getmsg_url")
                headers_vx = get_number_panel_headers(p)
                try:
                    res_vx = requests.get(getmsg_url, headers=headers_vx, timeout=15)
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    if res_vx.status_code == 200:
                        d = res_vx.json()
                        otp_payload = d.get("data") or {}
                        otps = otp_payload.get("otps", []) if isinstance(otp_payload, dict) else []
                        if isinstance(otps, list) and otps:
                            sample = otps[0]
                            panel_label = p.get("type", "Number API").replace(" Panel", "")
                            sample_message = str(sample.get("message") or sample.get("sms") or "")
                            sample_otp = str(sample.get("otp") or extract_otp_code(sample_message))
                            txt = f"✅ <b>{panel_label} Connection OK!</b>\n\n🔢 OTPs in queue: <b>{len(otps)}</b>\n\n<b>Sample Entry:</b>\n📱 Number: <code>{sample.get('number','?')}</code>\n📝 Message: <code>{html.escape(sample_message[:200])}</code>\n🔐 OTP: <code>{sample_otp}</code>"
                            send_message(chat_id, render_body_text(txt))
                        else:
                            panel_label = p.get("type", "Number API").replace(" Panel", "")
                            send_message(chat_id, render_body_text(f"✅ <b>{panel_label} Connected!</b> No OTPs in queue yet.\n\n<code>{html.escape(str(res_vx.text)[:300])}</code>"))
                    else:
                        panel_label = p.get("type", "Number API").replace(" Panel", "")
                        send_message(chat_id, render_body_text(f"❌ <b>{panel_label} Connection Failed!</b>\nHTTP {res_vx.status_code}\n<code>{html.escape(str(res_vx.text)[:300])}</code>"))
                except Exception as e:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    panel_label = p.get("type", "Number API").replace(" Panel", "")
                    send_message(chat_id, render_body_text(f"❌ <b>{panel_label} Error:</b> {html.escape(str(e))}"))
                return

        except Exception as e:
            if wait_msg_id: delete_message(chat_id, wait_msg_id)
            send_message(chat_id, render_body_text(f"❌ <b>Connection Failed!</b>\nError: {html.escape(str(e))}"))

    elif data == "abhi_control":
        if chat_id in user_states: del user_states[chat_id]
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>"), reply_markup=abhi_control_keyboard())

    elif data == "abhi_toggle_w":
        bot_settings["withdraw_on"] = not bot_settings["withdraw_on"]
        save_db()
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>"), reply_markup=abhi_control_keyboard())

    elif data == "abhi_toggle_prem_emoji":
        bot_settings["premium_emoji_on"] = not bot_settings.get("premium_emoji_on", False)
        save_db()
        status = "✅ ON" if bot_settings["premium_emoji_on"] else "❌ OFF"
        answer_callback(call["id"], f"✨ Premium Emoji {status}", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>ARIYAN CONTROL PANEL</b>"), reply_markup=abhi_control_keyboard())

    elif data == "manage_w_methods":
        edit_message(chat_id, msg_id, render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())

    elif data == "add_wm":
        user_states[chat_id] = "wait_for_add_wm"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the name of the new Withdrawal Method:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_w_methods", "style": "danger"}]]})

    elif data.startswith("del_wm_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["w_methods"]):
            del bot_settings["w_methods"][idx]
            save_db()
            answer_callback(call["id"], "✅ Method deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())

    elif data == "main_developer":
        dev_msg = render_body_text(
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👨‍💻 <b>MAIN DEVELOPER</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "🆔 <b>Name:</b> Ariyan Ahamed Ari\n"
            "👤 <b>Username:</b> @Ariyan_Ahamed_Ari\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "📣 <b>Channel:</b> @Ariyan_Earning_Shop\n"
            "🌐 <b>Facebook:</b> <a href='https://www.facebook.com/valobashi.puttul'>Click Here</a>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "✨ <i>This bot is developed & maintained by Ariyan Ahamed Ari</i>\n"
            "━━━━━━━━━━━━━━━━━━━━"
        )
        kb = {"inline_keyboard": [
            [{"text": "👤 Profile", "url": "https://t.me/Ariyan_Ahamed_Ari", "style": "primary"},
             {"text": "📣 Channel", "url": "https://t.me/Ariyan_Earning_Shop", "style": "success"}],
            [{"text": "🌐 Facebook", "url": "https://www.facebook.com/valobashi.puttul", "style": "primary"}],
            [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "abhi_control", "style": "danger"}]
        ]}
        edit_message(chat_id, msg_id, dev_msg, reply_markup=kb)

    elif data.startswith("abhi_"):
        key = data.replace("abhi_", "")
        key_map = {"min_w": "min_withdraw", "otp_r": "otp_reward", "ref_r": "refer_reward", "cool": "cooldown", "num_req": "num_req", "sup_link": "support_link", "w_group": "w_group"}
        if key in key_map:
            temp_data[chat_id] = {"msg_id": msg_id, "key": key_map[key]}
            user_states[chat_id] = "set_abhi"
            cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_abhi_edit", "style": "danger"}]]}
            edit_message(chat_id, msg_id, render_body_text(f"📝 Please send the new value for <code>{key_map[key]}</code>:"), reply_markup=cancel_kb)
            answer_callback(call["id"])

    elif data == "change_service":
        # The current number should no longer remain active after changing the
        # service, so expire it before reusing the same Telegram message.
        expire_previous_number(chat_id)
        if not get_available_services():
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['no']} No numbers or services available!"))
        else:
            txt, markup = get_service_selection_ui()
            edit_message(chat_id, msg_id, txt, reply_markup=markup)

    elif data == "change_country":
        active_session = user_active_sessions.get(chat_id, {})
        service = active_session.get("service")
        if not service:
            answer_callback(call["id"], "❌ The current service could not be identified.", show_alert=True)
            return
        expire_previous_number(chat_id)
        txt, markup = get_country_selection_ui(service)
        edit_message(chat_id, msg_id, txt, reply_markup=markup)

    elif data == "toggle_cc":
        active_session = user_active_sessions.get(chat_id)
        if not active_session:
            answer_callback(call["id"], "❌ This number session has expired.", show_alert=True)
            return

        active_session["remove_cc"] = not active_session.get("remove_cc", False)
        target_msg_id = active_session.get("msg_id", msg_id)
        shown, _disp_error = show_waiting_screen(
            chat_id,
            target_msg_id,
            waiting_sms_keyboard(active_session),
            active_session,
        )
        answer_callback(call["id"], "" if shown else "❌ Could not refresh the message")

    elif data.startswith("svc_pg_"):
        page_text = data.rsplit("_", 1)[1]
        if not page_text.isdigit():
            return
        txt, markup = get_service_selection_ui(int(page_text))
        edit_message(chat_id, msg_id, txt, reply_markup=markup)

    elif data.startswith("cn_pg_"):
        page_text, _, service = data[len("cn_pg_"):].partition("_")
        if not page_text.isdigit() or not service:
            return
        txt, markup = get_country_selection_ui(service, int(page_text))
        edit_message(chat_id, msg_id, txt, reply_markup=markup)

    elif data.startswith("g_s_"):
        service = data.split("g_s_", 1)[1]
        if not get_number_source_options(service):
            answer_callback(call["id"], "❌ This service is not available.", show_alert=True)
            return
        txt, markup = get_country_selection_ui(service)
        edit_message(chat_id, msg_id, txt, reply_markup=markup)

    elif data.startswith("g_c_") or data.startswith("c_n_"):
        # 1. Global cooldown check (for all number methods)
        now = time.time()
        if now - user_cooldowns.get(chat_id, 0) < bot_settings["cooldown"]:
            answer_callback(call["id"], f"⌛ Please wait {int(bot_settings['cooldown'] - (now - user_cooldowns.get(chat_id, 0)))}s.", show_alert=True)
            return
        
        # Cooldown update
        user_cooldowns[chat_id] = now
        
        # Clean the previous session, but keep its message visible until the
        # new screen has really been rendered.
        previous_msg_id = expire_previous_number(chat_id, mark_expired=False)

        # If coming from search number
        if data.startswith("c_n_s_"):
            parts_s = data.split("_")
            query = parts_s[3]
            service_from_cb = parts_s[4] if len(parts_s) > 4 else None
            
            edit_message(chat_id, msg_id, render_body_text("⌛ <i>Processing... Finding Number...</i>"))
            wait_msg_id = msg_id

            fetched_nums = []
            num_needed = max(1, int(bot_settings.get("num_req", 1)))
            for _ in range(num_needed):
                num_str, _panel = claim_panel_number_by_prefix(query)
                if num_str and num_str not in fetched_nums:
                    fetched_nums.append(num_str)
                    voltx_assigned_numbers[num_str] = chat_id
                    total_assigned_stats += 1

            if not fetched_nums:
                answer_callback(call["id"], "❌ Number out of stock!", show_alert=True)
                delete_message(chat_id, wait_msg_id)
                return
            save_db()

            kb = []
            if service_from_cb:
                app_full_name, _ = get_service_info_html(service_from_cb)
                emoji_id_srv = "5337302974806922068"
                for app_key, app_data in bot_settings.get("premium_apps", {}).items():
                    if service_from_cb.upper() == app_key or service_from_cb.upper() in app_key or app_key in service_from_cb.upper():
                        if "id" in app_data: emoji_id_srv = app_data["id"]; break
                kb.append([{"text": f"{app_full_name}", "icon_custom_emoji_id": emoji_id_srv, "callback_data": "ignore", "style": "success"}])

            flags_db = bot_settings.get("premium_flags", {})
            for num in fetched_nums:
                _, iso = get_flag_and_code(num)
                display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                emoji_id = DEFAULT_FLAG_CUSTOM_EMOJI_ID
                for flag_code, flag_data in flags_db.items():
                    if iso == flag_data.get("iso"):
                        if "id" in flag_data: emoji_id = flag_data["id"]; break
                kb.append([{"text": f"{display_num}", "icon_custom_emoji_id": emoji_id, "copy_text": {"text": display_num}, "style": "primary"}])
            kb.append(waiting_sms_cc_button())
            kb.append([{"text": "Change Number", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"c_n_s_{query}", "style": "danger"}] + otp_group_row())
            kb.extend(waiting_sms_navigation_buttons())
            
            c_btns = bot_settings["custom_messages"].get("search_number", {}).get("buttons", [])
            for c_b in c_btns: 
                b_copy = c_b.copy()
                if "style" not in b_copy: b_copy["style"] = "primary"
                kb.append([b_copy])
            kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
            
            edit_message(chat_id, wait_msg_id, render_body_text("╔═══════════════╗\n║ 💬 Waiting For SMS...\n╚═══════════════╝"), reply_markup={"inline_keyboard": kb})
            user_active_sessions[chat_id] = {
                "msg_id": wait_msg_id,
                "nums": fetched_nums,
                "service": service_from_cb,
                "country": None,
                "remove_cc": False,
                "change_callback": f"c_n_s_{query}",
                "custom_menu": "search_number",
            }
            return

        # If coming from a service button. Split from the right so service
        # names containing underscores still resolve correctly.
        payload = data[4:]
        selected_panel_idx = None
        selected_source = ""
        if "__" in payload:
            payload, source_marker = payload.rsplit("__", 1)
            if source_marker.startswith("P"):
                try:
                    selected_panel_idx = int(source_marker[1:])
                    selected_source = "panel"
                except ValueError:
                    selected_panel_idx = None
            elif source_marker.startswith("S"):
                selected_source = source_marker[1:]
        try:
            service, country = payload.rsplit("_", 1)
        except ValueError:
            answer_callback(call["id"], "❌ Invalid service/country selection.", show_alert=True)
            return
        source_callback_suffix = ""
        if selected_panel_idx is not None:
            source_callback_suffix = f"__P{selected_panel_idx}"
        elif selected_source:
            source_callback_suffix = f"__S{selected_source}"

        # Hidden catalog entries must stay unreachable even from old buttons.
        if selected_panel_idx is not None:
            selected_panel = get_number_panel_for_source(selected_panel_idx)
            if selected_panel and (
                is_panel_service_hidden(selected_panel, service)
                or is_panel_country_hidden(selected_panel, service, country)
            ):
                answer_callback(call["id"], "❌ This service/country is not available.", show_alert=True)
                return

        # If a panel-specific country was selected, use only that panel.
        # Never fall through to another number panel or a different source.
        panel_ranges = []
        source_panel = None

        if selected_panel_idx is not None:
            source_panel = get_number_panel_for_source(selected_panel_idx)
            if source_panel:
                panel_ranges = get_panel_ranges(source_panel, service, country)

        if selected_panel_idx is not None and not panel_ranges:
            answer_callback(call["id"], "❌ No range is configured for this selected panel.", show_alert=True)
            if data.startswith("c_n_"):
                delete_message(chat_id, msg_id)
            return


        if panel_ranges and len(panel_ranges) > 0:
            if not source_panel:
                answer_callback(call["id"], "❌ Selected panel is not configured or is OFF.", show_alert=True)
                if data.startswith("c_n_"): delete_message(chat_id, msg_id)
                return
            if source_panel:
                edit_message(chat_id, msg_id, render_body_text("⌛ <i>Processing... Getting Numbers...</i>"))
                num_to_fetch = bot_settings.get("num_req", 1)
                fetched_nums, last_err = fetch_numbers_from_number_panel(
                    source_panel,
                    panel_ranges,
                    num_to_fetch,
                    service,
                )
                for num_str in fetched_nums:
                    voltx_assigned_numbers[num_str] = chat_id
                    total_assigned_stats += 1
                while len(voltx_assigned_numbers) > 5000:
                    voltx_assigned_numbers.pop(next(iter(voltx_assigned_numbers)))

                if fetched_nums:
                    save_db()
                    app_full_name, _ = get_service_info_html(service)
                    emoji_id_srv = "5337302974806922068"
                    for app_key_s, app_data_s in bot_settings.get("premium_apps", {}).items():
                        if service.upper() == app_key_s or service.upper() in app_key_s or app_key_s in service.upper():
                            if "id" in app_data_s: emoji_id_srv = app_data_s["id"]; break
                    flags_db = bot_settings.get("premium_flags", {})
                    kb = [[{"text": f"{app_full_name}", "icon_custom_emoji_id": emoji_id_srv, "callback_data": "ignore", "style": "success"}]]
                    for num_str in fetched_nums:
                        display_num = f"+{num_str}" if not num_str.startswith("+") else num_str
                        _, iso = get_flag_and_code(num_str)
                        emoji_id_flag = DEFAULT_FLAG_CUSTOM_EMOJI_ID
                        for flag_code, flag_data in flags_db.items():
                            if iso == flag_data.get("iso"):
                                if "id" in flag_data: emoji_id_flag = flag_data["id"]; break
                        kb.append([{"text": f"{display_num}", "icon_custom_emoji_id": emoji_id_flag, "copy_text": {"text": display_num}, "style": "primary"}])
                    kb.extend(waiting_action_rows(
                        f"c_n_{service}_{country}{source_callback_suffix}",
                        custom_menu="get_number",
                    ))
                    shown, disp_error = show_waiting_screen(chat_id, msg_id, kb, {
                        "nums": fetched_nums,
                        "service": service,
                        "country": country,
                        "remove_cc": False,
                        "change_callback": f"c_n_{service}_{country}{source_callback_suffix}",
                        "custom_menu": "get_number",
                        "panel": str(source_panel.get("name") or "") if isinstance(source_panel, dict) else "",
                    }, panel=source_panel if isinstance(source_panel, dict) else None)
                    if shown:
                        _expire_old_screen(chat_id, previous_msg_id)
                        print(f"✅ Panel number shown to {chat_id}: {', '.join(fetched_nums)} ({source_panel.get('name') if isinstance(source_panel, dict) else 'panel'})")
                    else:
                        answer_callback(call["id"], f"❌ Telegram error: {disp_error[:120]}", show_alert=True)
                    return  # number claimed by panel — never fall through to delete
                else:
                    err_text = f"❌ {str(last_err)[:150]}" if last_err else "❌ Number out of stock!"
                    answer_callback(call["id"], err_text, show_alert=True)
                    if data.startswith("c_n_"): delete_message(chat_id, msg_id)
                    else: edit_message(chat_id, msg_id, render_body_text("❌ <b>Number out of stock!</b>\nTry again later."), reply_markup={"inline_keyboard": [[{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]})
        if data.startswith("c_n_"): delete_message(chat_id, msg_id)
        return

    elif data.startswith("wapp_") or data.startswith("wrej_"):
        # Admin check (need to check User ID)
        user_id_clicked = call.get("from", {}).get("id", chat_id)
        if not is_admin(user_id_clicked):
            answer_callback(call["id"], "🚫 Only Bot Admins can process withdrawals!", show_alert=True)
            return

        action = "APPROVE" if data.startswith("wapp_") else "REJECT"
        req_id = data.replace("wapp_", "").replace("wrej_", "")

        ok, message, next_id = process_withdrawal_action(req_id, action, user_id_clicked)
        plain_message = message.replace("<b>", "").replace("</b>", "")
        if not ok:
            answer_callback(call["id"], plain_message, show_alert=True)
            return

        answer_callback(call["id"], plain_message, show_alert=True)
        # Keep the notification card readable, then continue the queue in the same
        # message so the admin can review the next request immediately.
        try:
            status_word = "APPROVED" if action == "APPROVE" else "REJECTED"
            edit_message(chat_id, msg_id, render_body_text(
                f"{PEM['money']} <b>WITHDRAWAL {status_word}</b>\n" + "\u2501" * 16 +
                f"\n{message}\n🧾 <code>{html.escape(str(req_id))}</code>"
            ), reply_markup={"inline_keyboard": [
                [{"text": f"⏭ Next pending ({len(pending_withdrawal_ids())})", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wd_pending", "style": "success"}],
            ]})
        except Exception:
            pass

def flush_old_updates():
    """Skip all pending Telegram updates so old messages are not reprocessed on restart."""
    try:
        res = api_call("getUpdates?offset=-1&timeout=0")
        if res and "result" in res and res["result"]:
            last_id = res["result"][-1]["update_id"]
            api_call(f"getUpdates?offset={last_id + 1}&timeout=0")
            print(f"🧹 Flushed old Telegram updates (last_id={last_id})")
        else:
            print("🧹 No pending Telegram updates to flush.")
    except Exception as e:
        print(f"⚠️ Could not flush old updates: {e}")

def _report_handler_error(chat_id, is_callback=False, callback_id=None):
    """Tell the user something went wrong instead of dying silently."""
    try:
        if is_callback and callback_id:
            answer_callback(callback_id, "⚠️ Something went wrong — please try again.", show_alert=True)
    except Exception:
        pass
    try:
        if chat_id:
            send_message(chat_id, render_body_text(
                "⚠️ <b>Something went wrong.</b>\n\n"
                "Session গুলিয়ে গিয়েছিল — আবার শুরু করুন। /start চাপুন।"
            ), reply_markup=main_menu(chat_id))
    except Exception:
        pass


def _safe_process(handler, payload, is_callback=False):
    """Run one update, log any error, reset that chat's state and keep the bot alive."""
    chat_id = None
    callback_id = None
    try:
        if isinstance(payload, dict):
            if is_callback:
                callback_id = payload.get("id")
                message = payload.get("message") or payload.get("channel_post") or {}
                chat_id = (message.get("chat") or {}).get("id") or (payload.get("from") or {}).get("id")
            else:
                chat_id = (payload.get("chat") or {}).get("id") or (payload.get("from") or {}).get("id")
        handler(payload)
    except Exception:
        print("💥 Handler crashed — recovering:")
        traceback.print_exc()
        try:
            if chat_id in user_states:
                del user_states[chat_id]
            if chat_id in temp_data:
                del temp_data[chat_id]
        except Exception:
            pass
        _report_handler_error(chat_id, is_callback=is_callback, callback_id=callback_id)


def main():
    global BOT_USERNAME
    res = api_call("getMe")
    if res.get("ok"): BOT_USERNAME = res["result"]["username"]
    print(f"🤖 Bot is starting... @{BOT_USERNAME}")
    
    # ♻️ Rebuild the pending withdrawal queue from the JSON DB (survives restarts)
    rebuild_pending_withdrawals()

    # 🧹 Flush old updates BEFORE starting background threads
    flush_old_updates()

    # Main categories are shown automatically on every MRSXSMS panel.
    for _panel in bot_settings.get("panels", []):
        if isinstance(_panel, dict) and _panel.get("type") == MRSXSMS_PANEL_TYPE:
            ensure_mrsxsms_main_categories(_panel)
    save_db()

    threading.Thread(target=panel_monitor_thread, daemon=True).start()
    print("📡 Background APIs & Panel Monitor Started!")
    
    # 🌟 PRO-LEVEL FAST SYSTEM: 500 Workers Pool
    executor = ThreadPoolExecutor(max_workers=500)
    
    offset = None
    while True:
        try:
            updates = api_call(f"getUpdates?timeout=50&offset={offset}")
            if updates and "result" in updates:
                for update in updates["result"]:
                    offset = update["update_id"] + 1
                    if "message" in update:
                        executor.submit(_safe_process, handle_message, update["message"])
                    elif "callback_query" in update:
                        executor.submit(_safe_process, handle_callback, update["callback_query"], True)
        except Exception as e:
            time.sleep(2)

# ==========================================
# Keep-Alive Web Server (UptimeRobot ping)
# ==========================================
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")
    def log_message(self, format, *args):
        pass  # লগ স্প্যাম বন্ধ

def run_keep_alive():
    server = HTTPServer(("0.0.0.0", 8000), KeepAliveHandler)
    server.serve_forever()

if __name__ == "__main__":
    threading.Thread(target=run_keep_alive, daemon=True).start()
    print("🌐 Keep-Alive server started on port 8000")
    main()