import os, json, time
from datetime import datetime
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import requests
import concurrent.futures
import yfinance as yf
from anthropic import Anthropic
from dotenv import load_dotenv

_env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(_env_path, override=True)
if not os.environ.get('ANTHROPIC_API_KEY') and os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith('#') and '=' in _line:
                _k, _v = _line.split('=', 1)
                os.environ[_k.strip()] = _v.strip()

app = Flask(__name__, static_folder='public')
CORS(app)

# ── Stock universe: (name, sector, cap)
# cap: mega >$200B | large $10-200B | mid $2-10B | small <$2B
_RAW = {
    # ════════════════════ TECHNOLOGY ════════════════════
    # Mega
    'AAPL':  ('Apple Inc.',                    'Technology',   'mega'),
    'MSFT':  ('Microsoft Corp.',               'Technology',   'mega'),
    'NVDA':  ('NVIDIA Corp.',                  'Technology',   'mega'),
    'GOOGL': ('Alphabet Inc.',                 'Technology',   'mega'),
    'META':  ('Meta Platforms Inc.',           'Technology',   'mega'),
    'AVGO':  ('Broadcom Inc.',                 'Technology',   'mega'),
    'ORCL':  ('Oracle Corp.',                  'Technology',   'mega'),
    'TSM':   ('Taiwan Semiconductor',          'Technology',   'mega'),
    # Large
    'AMD':   ('Advanced Micro Devices',        'Technology',   'large'),
    'INTC':  ('Intel Corp.',                   'Technology',   'large'),
    'CRM':   ('Salesforce Inc.',               'Technology',   'large'),
    'ADBE':  ('Adobe Inc.',                    'Technology',   'large'),
    'NOW':   ('ServiceNow Inc.',               'Technology',   'large'),
    'QCOM':  ('Qualcomm Inc.',                 'Technology',   'large'),
    'TXN':   ('Texas Instruments',             'Technology',   'large'),
    'MU':    ('Micron Technology',             'Technology',   'large'),
    'AMAT':  ('Applied Materials',             'Technology',   'large'),
    'LRCX':  ('Lam Research Corp.',            'Technology',   'large'),
    'KLAC':  ('KLA Corp.',                     'Technology',   'large'),
    'ADI':   ('Analog Devices',                'Technology',   'large'),
    'MCHP':  ('Microchip Technology',          'Technology',   'large'),
    'CDNS':  ('Cadence Design Systems',        'Technology',   'large'),
    'SNPS':  ('Synopsys Inc.',                 'Technology',   'large'),
    'PANW':  ('Palo Alto Networks',            'Technology',   'large'),
    'CRWD':  ('CrowdStrike Holdings',          'Technology',   'large'),
    'FTNT':  ('Fortinet Inc.',                 'Technology',   'large'),
    'NET':   ('Cloudflare Inc.',               'Technology',   'large'),
    'IBM':   ('IBM Corp.',                     'Technology',   'large'),
    'HPE':   ('Hewlett Packard Enterprise',    'Technology',   'large'),
    'DELL':  ('Dell Technologies',             'Technology',   'large'),
    'WDC':   ('Western Digital',               'Technology',   'large'),
    'STX':   ('Seagate Technology',            'Technology',   'large'),
    'NTAP':  ('NetApp Inc.',                   'Technology',   'large'),
    'NFLX':  ('Netflix Inc.',                  'Technology',   'large'),
    'PYPL':  ('PayPal Holdings',               'Technology',   'large'),
    'UBER':  ('Uber Technologies',             'Technology',   'large'),
    'PLTR':  ('Palantir Technologies',         'Technology',   'large'),
    'SNOW':  ('Snowflake Inc.',                'Technology',   'large'),
    'VRT':   ('Vertiv Holdings',               'Technology',   'large'),
    'SMCI':  ('Super Micro Computer',          'Technology',   'large'),
    'NTNX':  ('Nutanix Inc.',                  'Technology',   'large'),
    # Mid
    'DDOG':  ('Datadog Inc.',                  'Technology',   'mid'),
    'ZS':    ('Zscaler Inc.',                  'Technology',   'mid'),
    'MDB':   ('MongoDB Inc.',                  'Technology',   'mid'),
    'TWLO':  ('Twilio Inc.',                   'Technology',   'mid'),
    'OKTA':  ('Okta Inc.',                     'Technology',   'mid'),
    'TEAM':  ('Atlassian Corp.',               'Technology',   'mid'),
    'HUBS':  ('HubSpot Inc.',                  'Technology',   'mid'),
    'BILL':  ('BILL Holdings',                 'Technology',   'mid'),
    'PAYC':  ('Paycom Software',               'Technology',   'mid'),
    'AI':    ('C3.ai Inc.',                    'Technology',   'mid'),
    'SOUN':  ('SoundHound AI',                 'Technology',   'mid'),
    'AFRM':  ('Affirm Holdings',               'Technology',   'mid'),
    'IONQ':  ('IonQ Inc.',                     'Technology',   'mid'),
    'GTLB':  ('GitLab Inc.',                   'Technology',   'mid'),
    'FROG':  ('JFrog Ltd.',                    'Technology',   'mid'),
    'DOCN':  ('DigitalOcean Holdings',         'Technology',   'mid'),
    'APPN':  ('Appian Corp.',                  'Technology',   'mid'),
    'UPST':  ('Upstart Holdings',              'Technology',   'mid'),
    'NCNO':  ('nCino Inc.',                    'Technology',   'mid'),
    'ALTR':  ('Altair Engineering',            'Technology',   'mid'),
    # Small
    'BBAI':  ('BigBear.ai Holdings',           'Technology',   'small'),
    'PAYO':  ('Payoneer Global',               'Technology',   'small'),
    'VERI':  ('Veritone Inc.',                 'Technology',   'small'),
    'PRTH':  ('Priority Technology Holdings', 'Technology',   'small'),
    'IDCC':  ('InterDigital Inc.',             'Technology',   'small'),
    'MTSI':  ('MACOM Technology',              'Technology',   'small'),
    'AAOI':  ('Applied Optoelectronics',       'Technology',   'small'),
    'KOPN':  ('Kopin Corp.',                   'Technology',   'small'),
    'AITX':  ('Artificial Intelligence Tech.','Technology',   'small'),

    # ════════════════════ HEALTHCARE ════════════════════
    # Mega
    'UNH':   ('UnitedHealth Group',            'Healthcare',   'mega'),
    'LLY':   ('Eli Lilly and Company',         'Healthcare',   'mega'),
    'MRK':   ('Merck & Co.',                   'Healthcare',   'mega'),
    'ABBV':  ('AbbVie Inc.',                   'Healthcare',   'mega'),
    'PFE':   ('Pfizer Inc.',                   'Healthcare',   'mega'),
    'JNJ':   ('Johnson & Johnson',             'Healthcare',   'mega'),
    # Large
    'AMGN':  ('Amgen Inc.',                    'Healthcare',   'large'),
    'GILD':  ('Gilead Sciences',               'Healthcare',   'large'),
    'ISRG':  ('Intuitive Surgical',            'Healthcare',   'large'),
    'CVS':   ('CVS Health Corp.',              'Healthcare',   'large'),
    'CI':    ('Cigna Group',                   'Healthcare',   'large'),
    'HUM':   ('Humana Inc.',                   'Healthcare',   'large'),
    'VRTX':  ('Vertex Pharmaceuticals',        'Healthcare',   'large'),
    'REGN':  ('Regeneron Pharmaceuticals',     'Healthcare',   'large'),
    'BMY':   ('Bristol-Myers Squibb',          'Healthcare',   'large'),
    'SYK':   ('Stryker Corp.',                 'Healthcare',   'large'),
    'MDT':   ('Medtronic plc',                 'Healthcare',   'large'),
    'ABT':   ('Abbott Laboratories',           'Healthcare',   'large'),
    'ZBH':   ('Zimmer Biomet Holdings',        'Healthcare',   'large'),
    'BSX':   ('Boston Scientific',             'Healthcare',   'large'),
    'EW':    ('Edwards Lifesciences',          'Healthcare',   'large'),
    'HOLX':  ('Hologic Inc.',                  'Healthcare',   'large'),
    'IDXX':  ('IDEXX Laboratories',            'Healthcare',   'large'),
    'TMO':   ('Thermo Fisher Scientific',      'Healthcare',   'large'),
    'DHR':   ('Danaher Corp.',                 'Healthcare',   'large'),
    'IQV':   ('IQVIA Holdings',                'Healthcare',   'large'),
    'A':     ('Agilent Technologies',          'Healthcare',   'large'),
    'WAT':   ('Waters Corp.',                  'Healthcare',   'large'),
    'BDX':   ('Becton Dickinson',              'Healthcare',   'large'),
    'BAX':   ('Baxter International',          'Healthcare',   'large'),
    'ALGN':  ('Align Technology',              'Healthcare',   'large'),
    'DXCM':  ('Dexcom Inc.',                   'Healthcare',   'large'),
    'PODD':  ('Insulet Corp.',                 'Healthcare',   'large'),
    'GEHC':  ('GE HealthCare Technologies',    'Healthcare',   'large'),
    # Mid
    'HALO':  ('Halozyme Therapeutics',         'Healthcare',   'mid'),
    'ACAD':  ('ACADIA Pharmaceuticals',        'Healthcare',   'mid'),
    'PCVX':  ('Vaxcyte Inc.',                  'Healthcare',   'mid'),
    'EXEL':  ('Exelixis Inc.',                 'Healthcare',   'mid'),
    'NUVL':  ('Nuvalent Inc.',                 'Healthcare',   'mid'),
    'RVMD':  ('Revolution Medicines',          'Healthcare',   'mid'),
    'KRTX':  ('Karuna Therapeutics',           'Healthcare',   'mid'),
    'ARWR':  ('Arrowhead Pharmaceuticals',     'Healthcare',   'mid'),
    'PRCT':  ('Procept BioRobotics',           'Healthcare',   'mid'),
    'ENSG':  ('Ensign Group',                  'Healthcare',   'mid'),
    'RDNT':  ('RadNet Inc.',                   'Healthcare',   'mid'),
    'DOCS':  ('Doximity Inc.',                 'Healthcare',   'mid'),
    'OMCL':  ('Omnicell Inc.',                 'Healthcare',   'mid'),
    'ROIV':  ('Roivant Sciences',              'Healthcare',   'mid'),
    # Small
    'MGNX':  ('MacroGenics Inc.',              'Healthcare',   'small'),
    'NVAX':  ('Novavax Inc.',                  'Healthcare',   'small'),
    'PRTA':  ('Prothena Corp.',                'Healthcare',   'small'),
    'INVA':  ('Innoviva Inc.',                 'Healthcare',   'small'),
    'FOLD':  ('Amicus Therapeutics',           'Healthcare',   'small'),
    'NKTR':  ('Nektar Therapeutics',           'Healthcare',   'small'),
    'ACRS':  ('Aclaris Therapeutics',          'Healthcare',   'small'),
    'ARDX':  ('Ardelyx Inc.',                  'Healthcare',   'small'),
    'FGEN':  ('FibroGen Inc.',                 'Healthcare',   'small'),

    # ════════════════════ FINANCE ════════════════════
    # Mega
    'JPM':   ('JPMorgan Chase & Co.',          'Finance',      'mega'),
    'BAC':   ('Bank of America Corp.',         'Finance',      'mega'),
    'V':     ('Visa Inc.',                     'Finance',      'mega'),
    'MA':    ('Mastercard Inc.',               'Finance',      'mega'),
    'BRK-B': ('Berkshire Hathaway',            'Finance',      'mega'),
    'WFC':   ('Wells Fargo & Co.',             'Finance',      'mega'),
    # Large
    'GS':    ('Goldman Sachs Group',           'Finance',      'large'),
    'MS':    ('Morgan Stanley',                'Finance',      'large'),
    'AXP':   ('American Express Co.',          'Finance',      'large'),
    'SPGI':  ('S&P Global Inc.',               'Finance',      'large'),
    'MCO':   ('Moody\'s Corp.',                'Finance',      'large'),
    'BLK':   ('BlackRock Inc.',                'Finance',      'large'),
    'COF':   ('Capital One Financial',         'Finance',      'large'),
    'USB':   ('U.S. Bancorp',                  'Finance',      'large'),
    'PNC':   ('PNC Financial Services',        'Finance',      'large'),
    'TFC':   ('Truist Financial',              'Finance',      'large'),
    'SCHW':  ('Charles Schwab Corp.',          'Finance',      'large'),
    'ICE':   ('Intercontinental Exchange',     'Finance',      'large'),
    'CME':   ('CME Group Inc.',                'Finance',      'large'),
    'CB':    ('Chubb Ltd.',                    'Finance',      'large'),
    'AIG':   ('American International Group', 'Finance',      'large'),
    'MET':   ('MetLife Inc.',                  'Finance',      'large'),
    'PRU':   ('Prudential Financial',          'Finance',      'large'),
    'AFL':   ('Aflac Inc.',                    'Finance',      'large'),
    'ALL':   ('Allstate Corp.',                'Finance',      'large'),
    'PGR':   ('Progressive Corp.',             'Finance',      'large'),
    'MMC':   ('Marsh & McLennan',              'Finance',      'large'),
    'AON':   ('Aon plc',                       'Finance',      'large'),
    'MSCI':  ('MSCI Inc.',                     'Finance',      'large'),
    'NDAQ':  ('Nasdaq Inc.',                   'Finance',      'large'),
    'FDS':   ('FactSet Research Systems',      'Finance',      'large'),
    'RJF':   ('Raymond James Financial',       'Finance',      'large'),
    'NTRS':  ('Northern Trust Corp.',          'Finance',      'large'),
    'STT':   ('State Street Corp.',            'Finance',      'large'),
    'DFS':   ('Discover Financial Services',   'Finance',      'large'),
    'SYF':   ('Synchrony Financial',           'Finance',      'large'),
    'ALLY':  ('Ally Financial Inc.',           'Finance',      'large'),
    'WEX':   ('WEX Inc.',                      'Finance',      'large'),
    'FISV':  ('Fiserv Inc.',                   'Finance',      'large'),
    'FIS':   ('Fidelity National Info.',       'Finance',      'large'),
    'GPN':   ('Global Payments Inc.',          'Finance',      'large'),
    'SQ':    ('Block Inc.',                    'Finance',      'large'),
    # Mid
    'SOFI':  ('SoFi Technologies',             'Finance',      'mid'),
    'LMND':  ('Lemonade Inc.',                 'Finance',      'mid'),
    'CUBI':  ('Customers Bancorp',             'Finance',      'mid'),
    'TCBI':  ('Texas Capital Bancshares',      'Finance',      'mid'),
    'OFG':   ('OFG Bancorp',                   'Finance',      'mid'),
    'CATY':  ('Cathay General Bancorp',        'Finance',      'mid'),
    'FFIN':  ('First Financial Bankshares',    'Finance',      'mid'),
    'TRMK':  ('Trustmark Corp.',               'Finance',      'mid'),
    'CVBF':  ('CVB Financial Corp.',           'Finance',      'mid'),
    'CASH':  ('Pathward Financial',            'Finance',      'mid'),
    # Small
    'BANC':  ('Banc of California',            'Finance',      'small'),
    'CLBK':  ('Columbia Financial',            'Finance',      'small'),
    'ESSA':  ('ESSA Bancorp',                  'Finance',      'small'),
    'HFWA':  ('Heritage Financial Corp.',      'Finance',      'small'),
    'LBAI':  ('Lakeland Bancorp',              'Finance',      'small'),
    'IBCP':  ('Independent Bank Corp.',        'Finance',      'small'),

    # ════════════════════ CONSUMER ════════════════════
    # Mega
    'AMZN':  ('Amazon.com Inc.',               'Consumer',     'mega'),
    'TSLA':  ('Tesla Inc.',                    'Consumer',     'mega'),
    'WMT':   ('Walmart Inc.',                  'Consumer',     'mega'),
    'HD':    ('Home Depot Inc.',               'Consumer',     'mega'),
    'MCD':   ("McDonald's Corp.",              'Consumer',     'mega'),
    'NKE':   ('Nike Inc.',                     'Consumer',     'mega'),
    'COST':  ('Costco Wholesale Corp.',        'Consumer',     'mega'),
    'PG':    ('Procter & Gamble Co.',          'Consumer',     'mega'),
    'KO':    ('Coca-Cola Co.',                 'Consumer',     'mega'),
    'PEP':   ('PepsiCo Inc.',                  'Consumer',     'mega'),
    # Large
    'SBUX':  ('Starbucks Corp.',               'Consumer',     'large'),
    'TGT':   ('Target Corp.',                  'Consumer',     'large'),
    'LOW':   ("Lowe's Companies",              'Consumer',     'large'),
    'F':     ('Ford Motor Co.',                'Consumer',     'large'),
    'GM':    ('General Motors Co.',            'Consumer',     'large'),
    'CL':    ('Colgate-Palmolive Co.',         'Consumer',     'large'),
    'KMB':   ('Kimberly-Clark Corp.',          'Consumer',     'large'),
    'MO':    ('Altria Group Inc.',             'Consumer',     'large'),
    'PM':    ('Philip Morris International',   'Consumer',     'large'),
    'MDLZ':  ('Mondelez International',        'Consumer',     'large'),
    'GIS':   ('General Mills Inc.',            'Consumer',     'large'),
    'K':     ('Kellanova',                     'Consumer',     'large'),
    'MNST':  ('Monster Beverage Corp.',        'Consumer',     'large'),
    'EL':    ('Estee Lauder Companies',        'Consumer',     'large'),
    'RL':    ('Ralph Lauren Corp.',            'Consumer',     'large'),
    'TJX':   ('TJX Companies',                 'Consumer',     'large'),
    'ROST':  ('Ross Stores Inc.',              'Consumer',     'large'),
    'BURL':  ('Burlington Stores',             'Consumer',     'large'),
    'LULU':  ('Lululemon Athletica',           'Consumer',     'large'),
    'ANF':   ('Abercrombie & Fitch',           'Consumer',     'large'),
    'AEO':   ('American Eagle Outfitters',     'Consumer',     'large'),
    'URBN':  ('Urban Outfitters Inc.',         'Consumer',     'large'),
    'MGM':   ('MGM Resorts International',     'Consumer',     'large'),
    'LVS':   ('Las Vegas Sands Corp.',         'Consumer',     'large'),
    'WYNN':  ('Wynn Resorts Ltd.',             'Consumer',     'large'),
    'MAR':   ('Marriott International',        'Consumer',     'large'),
    'HLT':   ('Hilton Worldwide Holdings',     'Consumer',     'large'),
    'ABNB':  ('Airbnb Inc.',                   'Consumer',     'large'),
    'BKNG':  ('Booking Holdings',             'Consumer',     'large'),
    'EXPE':  ('Expedia Group',                 'Consumer',     'large'),
    'NCLH':  ('Norwegian Cruise Line',         'Consumer',     'large'),
    'CCL':   ('Carnival Corp.',                'Consumer',     'large'),
    'RCL':   ('Royal Caribbean Cruises',       'Consumer',     'large'),
    'NIO':   ('NIO Inc.',                      'Consumer',     'large'),
    'RIVN':  ('Rivian Automotive',             'Consumer',     'large'),
    'LCID':  ('Lucid Group Inc.',              'Consumer',     'large'),
    # Mid
    'RH':    ('RH (Restoration Hardware)',     'Consumer',     'mid'),
    'ELF':   ('e.l.f. Beauty Inc.',            'Consumer',     'mid'),
    'BOOT':  ('Boot Barn Holdings',            'Consumer',     'mid'),
    'CELH':  ('Celsius Holdings',              'Consumer',     'mid'),
    'BROS':  ('Dutch Bros Inc.',               'Consumer',     'mid'),
    'VSCO':  ('Victoria\'s Secret & Co.',      'Consumer',     'mid'),
    'CHPT':  ('ChargePoint Holdings',          'Consumer',     'mid'),
    'JOBY':  ('Joby Aviation Inc.',            'Consumer',     'mid'),
    'XPEV':  ('XPeng Inc.',                    'Consumer',     'mid'),
    'LI':    ('Li Auto Inc.',                  'Consumer',     'mid'),
    'PRGO':  ('Perrigo Company',               'Consumer',     'mid'),
    'SBH':   ('Sally Beauty Holdings',         'Consumer',     'mid'),
    'EAT':   ('Brinker International',         'Consumer',     'mid'),
    'TXRH':  ('Texas Roadhouse',               'Consumer',     'mid'),
    'DINE':  ('Dine Brands Global',            'Consumer',     'mid'),
    # Small
    'PLAY':  ("Dave & Buster's Entmt.",        'Consumer',     'small'),
    'CAKE':  ('Cheesecake Factory',            'Consumer',     'small'),
    'JACK':  ('Jack in the Box Inc.',          'Consumer',     'small'),
    'BJRI':  ("BJ's Restaurants",             'Consumer',     'small'),
    'CHUY':  ("Chuy's Holdings",               'Consumer',     'small'),
    'PTON':  ('Peloton Interactive',           'Consumer',     'small'),
    'RRGB':  ('Red Robin Gourmet Burgers',     'Consumer',     'small'),
    'DENN':  ("Denny's Corp.",                 'Consumer',     'small'),
    'FAT':   ('FAT Brands Inc.',               'Consumer',     'small'),
    'RICK':  ('RCI Hospitality Holdings',      'Consumer',     'small'),
    'KRUS':  ('Kura Sushi USA',                'Consumer',     'small'),
    'FRSH':  ('First Watch Restaurant Group', 'Consumer',     'small'),

    # ════════════════════ ENERGY ════════════════════
    # Mega
    'XOM':   ('Exxon Mobil Corp.',             'Energy',       'mega'),
    'CVX':   ('Chevron Corp.',                 'Energy',       'mega'),
    # Large
    'COP':   ('ConocoPhillips',                'Energy',       'large'),
    'SLB':   ('SLB (Schlumberger)',            'Energy',       'large'),
    'EOG':   ('EOG Resources',                 'Energy',       'large'),
    'MPC':   ('Marathon Petroleum',            'Energy',       'large'),
    'VLO':   ('Valero Energy Corp.',           'Energy',       'large'),
    'PSX':   ('Phillips 66',                   'Energy',       'large'),
    'OXY':   ('Occidental Petroleum',          'Energy',       'large'),
    'HAL':   ('Halliburton Co.',               'Energy',       'large'),
    'BKR':   ('Baker Hughes Co.',              'Energy',       'large'),
    'DVN':   ('Devon Energy Corp.',            'Energy',       'large'),
    'APA':   ('APA Corp.',                     'Energy',       'large'),
    'CTRA':  ('Coterra Energy',                'Energy',       'large'),
    'HES':   ('Hess Corp.',                    'Energy',       'large'),
    'MRO':   ('Marathon Oil Corp.',            'Energy',       'large'),
    'NOV':   ('NOV Inc.',                      'Energy',       'large'),
    'SU':    ('Suncor Energy',                 'Energy',       'large'),
    'CNQ':   ('Canadian Natural Resources',    'Energy',       'large'),
    'CVE':   ('Cenovus Energy',                'Energy',       'large'),
    'SM':    ('SM Energy Co.',                 'Energy',       'large'),
    'MTDR':  ('Matador Resources',             'Energy',       'large'),
    'CHRD':  ('Chord Energy Corp.',            'Energy',       'large'),
    # Mid
    'CIVI':  ('Civitas Resources',             'Energy',       'mid'),
    'VTLE':  ('Vital Energy Inc.',             'Energy',       'mid'),
    'GPOR':  ('Gulfport Energy',               'Energy',       'mid'),
    'REX':   ('REX Energy Corp.',              'Energy',       'mid'),
    'MGY':   ('Magnolia Oil & Gas',            'Energy',       'mid'),
    'TALO':  ('Talos Energy Inc.',             'Energy',       'mid'),
    # Small
    'NOG':   ('Northern Oil and Gas',          'Energy',       'small'),
    'ESTE':  ('Earthstone Energy',             'Energy',       'small'),
    'PHX':   ('PHX Minerals',                  'Energy',       'small'),
    'SRT':   ('StarTex Resources',             'Energy',       'small'),

    # ════════════════════ INDUSTRIALS ════════════════════
    # Large
    'CAT':   ('Caterpillar Inc.',              'Industrials',  'large'),
    'GE':    ('GE Aerospace',                  'Industrials',  'large'),
    'BA':    ('Boeing Co.',                    'Industrials',  'large'),
    'HON':   ('Honeywell International',       'Industrials',  'large'),
    'RTX':   ('RTX Corp.',                     'Industrials',  'large'),
    'DE':    ('Deere & Company',               'Industrials',  'large'),
    'LMT':   ('Lockheed Martin Corp.',         'Industrials',  'large'),
    'NOC':   ('Northrop Grumman Corp.',        'Industrials',  'large'),
    'GD':    ('General Dynamics Corp.',        'Industrials',  'large'),
    'LHX':   ('L3Harris Technologies',         'Industrials',  'large'),
    'MMM':   ('3M Company',                    'Industrials',  'large'),
    'EMR':   ('Emerson Electric Co.',          'Industrials',  'large'),
    'ETN':   ('Eaton Corp.',                   'Industrials',  'large'),
    'PH':    ('Parker-Hannifin Corp.',         'Industrials',  'large'),
    'ROP':   ('Roper Technologies',            'Industrials',  'large'),
    'ITW':   ('Illinois Tool Works',           'Industrials',  'large'),
    'DOV':   ('Dover Corp.',                   'Industrials',  'large'),
    'IR':    ('Ingersoll Rand Inc.',           'Industrials',  'large'),
    'AME':   ('AMETEK Inc.',                   'Industrials',  'large'),
    'XYL':   ('Xylem Inc.',                    'Industrials',  'large'),
    'IDEX':  ('IDEX Corp.',                    'Industrials',  'large'),
    'TT':    ('Trane Technologies',            'Industrials',  'large'),
    'FTV':   ('Fortive Corp.',                 'Industrials',  'large'),
    'MAS':   ('Masco Corp.',                   'Industrials',  'large'),
    'SWK':   ('Stanley Black & Decker',        'Industrials',  'large'),
    'FAST':  ('Fastenal Co.',                  'Industrials',  'large'),
    'GWW':   ('W.W. Grainger Inc.',            'Industrials',  'large'),
    'HWM':   ('Howmet Aerospace',              'Industrials',  'large'),
    'HXL':   ('Hexcel Corp.',                  'Industrials',  'large'),
    'AXON':  ('Axon Enterprise Inc.',          'Industrials',  'large'),
    'LDOS':  ('Leidos Holdings',               'Industrials',  'large'),
    'SAIC':  ('Science Applications Intl.',    'Industrials',  'large'),
    'BAH':   ('Booz Allen Hamilton',           'Industrials',  'large'),
    'VRSK':  ('Verisk Analytics',              'Industrials',  'large'),
    # Mid
    'MATX':  ('Matson Inc.',                   'Industrials',  'mid'),
    'EXP':   ('Eagle Materials',               'Industrials',  'mid'),
    'HURN':  ('Huron Consulting Group',        'Industrials',  'mid'),
    'GTES':  ('Gates Industrial Corp.',        'Industrials',  'mid'),
    'TDW':   ('Tidewater Inc.',                'Industrials',  'mid'),
    'NVST':  ('Envista Holdings',              'Industrials',  'mid'),
    'AWI':   ('Armstrong World Industries',    'Industrials',  'mid'),
    'AAON':  ('AAON Inc.',                     'Industrials',  'mid'),
    'AIN':   ('Albany International',          'Industrials',  'mid'),
    # Small
    'DXPE':  ('DXP Enterprises',               'Industrials',  'small'),
    'FSTR':  ('L.B. Foster Company',           'Industrials',  'small'),
    'MYE':   ('Myers Industries',              'Industrials',  'small'),
    'CIR':   ('CIRCOR International',          'Industrials',  'small'),
    'KFRC':  ('Kforce Inc.',                   'Industrials',  'small'),
    'ESNT':  ('Essent Group Ltd.',             'Industrials',  'small'),
    'DRQ':   ('Dril-Quip Inc.',                'Industrials',  'small'),
    'PRLB':  ('Proto Labs Inc.',               'Industrials',  'small'),

    # ════════════════════ TECHNOLOGY (additional) ════════════════════
    # Large
    'AKAM':  ('Akamai Technologies',           'Technology',   'large'),
    'CTSH':  ('Cognizant Technology',          'Technology',   'large'),
    'INFY':  ('Infosys Ltd.',                  'Technology',   'large'),
    'WIT':   ('Wipro Ltd.',                    'Technology',   'large'),
    'EPAM':  ('EPAM Systems',                  'Technology',   'large'),
    'GLOB':  ('Globant S.A.',                  'Technology',   'large'),
    'GDDY':  ('GoDaddy Inc.',                  'Technology',   'large'),
    'ZM':    ('Zoom Video Communications',     'Technology',   'large'),
    'DOCU':  ('DocuSign Inc.',                 'Technology',   'large'),
    'BOX':   ('Box Inc.',                      'Technology',   'large'),
    'DBX':   ('Dropbox Inc.',                  'Technology',   'large'),
    'VSAT':  ('Viasat Inc.',                   'Technology',   'large'),
    'JNPR':  ('Juniper Networks',              'Technology',   'large'),
    'FFIV':  ('F5 Inc.',                       'Technology',   'large'),
    'CHKP':  ('Check Point Software',         'Technology',   'large'),
    'VRNS':  ('Varonis Systems',               'Technology',   'large'),
    'TENB':  ('Tenable Holdings',              'Technology',   'large'),
    'QLYS':  ('Qualys Inc.',                   'Technology',   'large'),
    # Mid
    'SUMO':  ('Sumo Logic Inc.',               'Technology',   'mid'),
    'XPERI': ('Xperi Inc.',                    'Technology',   'mid'),
    'MTTR':  ('Matterport Inc.',               'Technology',   'mid'),
    'ACMR':  ('ACM Research',                  'Technology',   'mid'),
    'MAXN':  ('Maxeon Solar Technologies',     'Technology',   'mid'),
    'TGTX':  ('TG Therapeutics',               'Technology',   'mid'),
    'RELY':  ('Remitly Global Inc.',           'Technology',   'mid'),
    'CWAN':  ('Clearwater Analytics',          'Technology',   'mid'),
    'RAMP':  ('LiveRamp Holdings',             'Technology',   'mid'),
    'KVYO':  ('Klaviyo Inc.',                  'Technology',   'mid'),
    'BRZE':  ('Braze Inc.',                    'Technology',   'mid'),
    'TOST':  ('Toast Inc.',                    'Technology',   'mid'),
    'AMBA':  ('Ambarella Inc.',                'Technology',   'mid'),
    'LSCC':  ('Lattice Semiconductor',         'Technology',   'mid'),
    'POWI':  ('Power Integrations',            'Technology',   'mid'),
    'FORM':  ('FormFactor Inc.',               'Technology',   'mid'),
    'COHU':  ('Cohu Inc.',                     'Technology',   'mid'),
    # Small (additional)
    'CODA':  ('Coda Octopus Group',            'Technology',   'small'),
    'IOTS':  ('Iteris Inc.',                   'Technology',   'small'),
    'INPX':  ('Inpixon',                       'Technology',   'small'),
    'RMNI':  ('Rimini Street Inc.',            'Technology',   'small'),
    'CEVA':  ('CEVA Inc.',                     'Technology',   'small'),
    'OTRK':  ('Ontrak Inc.',                   'Technology',   'small'),
    'SPNS':  ('Sapiens International',         'Technology',   'small'),

    # ════════════════════ HEALTHCARE (additional) ════════════════════
    # Large
    'MCK':   ('McKesson Corp.',                'Healthcare',   'large'),
    'CAH':   ('Cardinal Health Inc.',          'Healthcare',   'large'),
    'COR':   ('Cencora Inc.',                  'Healthcare',   'large'),
    'HCA':   ('HCA Healthcare Inc.',           'Healthcare',   'large'),
    'THC':   ('Tenet Healthcare',              'Healthcare',   'large'),
    'UHS':   ('Universal Health Services',     'Healthcare',   'large'),
    'MOH':   ('Molina Healthcare',             'Healthcare',   'large'),
    'CNC':   ('Centene Corp.',                 'Healthcare',   'large'),
    'DVA':   ('DaVita Inc.',                   'Healthcare',   'large'),
    'INCY':  ('Incyte Corp.',                  'Healthcare',   'large'),
    'ALKS':  ('Alkermes plc',                  'Healthcare',   'large'),
    'JAZZ':  ('Jazz Pharmaceuticals',          'Healthcare',   'large'),
    'PFSI':  ('PennyMac Financial Services',   'Healthcare',   'large'),
    # Mid (additional)
    'AXSM':  ('Axsome Therapeutics',           'Healthcare',   'mid'),
    'DNLI':  ('Denali Therapeutics',           'Healthcare',   'mid'),
    'PTGX':  ('Protagonist Therapeutics',      'Healthcare',   'mid'),
    'KYMR':  ('Kymera Therapeutics',           'Healthcare',   'mid'),
    'RCKT':  ('Rocket Pharmaceuticals',        'Healthcare',   'mid'),
    'BLUE':  ('bluebird bio Inc.',             'Healthcare',   'mid'),
    'FATE':  ('Fate Therapeutics',             'Healthcare',   'mid'),
    'IMVT':  ('Immunovant Inc.',               'Healthcare',   'mid'),
    'KRYS':  ('Krystal Biotech',               'Healthcare',   'mid'),
    'LNTH':  ('Lantheus Holdings',             'Healthcare',   'mid'),
    'PTCT':  ('PTC Therapeutics',              'Healthcare',   'mid'),
    'SRPT':  ('Sarepta Therapeutics',          'Healthcare',   'mid'),
    'RARE':  ('Ultragenyx Pharmaceutical',     'Healthcare',   'mid'),
    'INSM':  ('Insmed Inc.',                   'Healthcare',   'mid'),
    # Small (additional)
    'RVNC':  ('Revance Therapeutics',          'Healthcare',   'small'),
    'ACTI':  ('Activision Blizzard',           'Healthcare',   'small'),
    'HRTX':  ('Heron Therapeutics',            'Healthcare',   'small'),
    'ENVA':  ('Enova International',           'Healthcare',   'small'),
    'CARA':  ('Cara Therapeutics',             'Healthcare',   'small'),
    'AVXL':  ('Anavex Life Sciences',          'Healthcare',   'small'),
    'CPRX':  ('Catalyst Pharmaceuticals',      'Healthcare',   'small'),
    'MNKD':  ('MannKind Corp.',                'Healthcare',   'small'),
    'SUPN':  ('Supernus Pharmaceuticals',      'Healthcare',   'small'),
    'EVAX':  ('Evaxion Biotech',               'Healthcare',   'small'),

    # ════════════════════ FINANCE (additional) ════════════════════
    # Large
    'HIG':   ('Hartford Financial Services',   'Finance',      'large'),
    'LNC':   ('Lincoln National Corp.',        'Finance',      'large'),
    'GL':    ('Globe Life Inc.',               'Finance',      'large'),
    'CINF':  ('Cincinnati Financial',          'Finance',      'large'),
    'EG':    ('Everest Group Ltd.',            'Finance',      'large'),
    'RNR':   ('RenaissanceRe Holdings',        'Finance',      'large'),
    'WR':    ('Westar Energy',                 'Finance',      'large'),
    'FNF':   ('Fidelity National Financial',   'Finance',      'large'),
    'FAF':   ('First American Financial',      'Finance',      'large'),
    'LPLA':  ('LPL Financial Holdings',        'Finance',      'large'),
    'SEIC':  ('SEI Investments Co.',           'Finance',      'large'),
    'SF':    ('Stifel Financial Corp.',        'Finance',      'large'),
    'PFG':   ('Principal Financial Group',     'Finance',      'large'),
    'VOYA':  ('Voya Financial Inc.',           'Finance',      'large'),
    'BEN':   ('Franklin Resources Inc.',       'Finance',      'large'),
    'IVZ':   ('Invesco Ltd.',                  'Finance',      'large'),
    'TROW':  ('T. Rowe Price Group',           'Finance',      'large'),
    # Mid (additional)
    'HLNE':  ('Hamilton Lane Inc.',            'Finance',      'mid'),
    'STEP':  ('StepStone Group',               'Finance',      'mid'),
    'BLUE2': ('Blue Owl Capital',              'Finance',      'mid'),
    'ARES':  ('Ares Management Corp.',         'Finance',      'mid'),
    'CG':    ('Carlyle Group Inc.',            'Finance',      'mid'),
    'KKR':   ('KKR & Co. Inc.',               'Finance',      'mid'),
    'APO':   ('Apollo Global Management',      'Finance',      'mid'),
    'BX':    ('Blackstone Inc.',               'Finance',      'large'),
    'TPG':   ('TPG Inc.',                      'Finance',      'mid'),
    'ACGL':  ('Arch Capital Group',            'Finance',      'mid'),
    'KNSL':  ('Kingsway Financial Services',   'Finance',      'mid'),
    'RYAN':  ('Ryan Specialty Holdings',       'Finance',      'mid'),
    'PGNY':  ('Progyny Inc.',                  'Finance',      'mid'),
    # Small (additional)
    'COHN':  ('Cohen & Company',               'Finance',      'small'),
    'GCMG':  ('GCM Grosvenor',                 'Finance',      'small'),
    'MFIN':  ('Medallion Financial',           'Finance',      'small'),
    'HBCP':  ('Home Bancorp Inc.',             'Finance',      'small'),
    'CFFI':  ('C&F Financial Corp.',           'Finance',      'small'),
    'OVLY':  ('Oak Valley Bancorp',            'Finance',      'small'),
    'RRBI':  ('Red River Bancshares',          'Finance',      'small'),
    'FBIZ':  ('First Business Financial',      'Finance',      'small'),

    # ════════════════════ CONSUMER (additional) ════════════════════
    # Large
    'YUM':   ('Yum! Brands Inc.',              'Consumer',     'large'),
    'QSR':   ('Restaurant Brands Intl.',       'Consumer',     'large'),
    'DPZ':   ('Domino\'s Pizza Inc.',          'Consumer',     'large'),
    'CMG':   ('Chipotle Mexican Grill',        'Consumer',     'large'),
    'DRI':   ('Darden Restaurants',            'Consumer',     'large'),
    'SHW':   ('Sherwin-Williams Co.',          'Consumer',     'large'),
    'CLX':   ('Clorox Co.',                    'Consumer',     'large'),
    'CHD':   ('Church & Dwight Co.',           'Consumer',     'large'),
    'COTY':  ('Coty Inc.',                     'Consumer',     'large'),
    'REV':   ('Revlon Inc.',                   'Consumer',     'large'),
    'HSY':   ('Hershey Co.',                   'Consumer',     'large'),
    'MKC':   ('McCormick & Company',           'Consumer',     'large'),
    'CPB':   ('Campbell Soup Co.',             'Consumer',     'large'),
    'SJM':   ('J.M. Smucker Co.',             'Consumer',     'large'),
    'HRL':   ('Hormel Foods Corp.',            'Consumer',     'large'),
    'TSN':   ('Tyson Foods Inc.',              'Consumer',     'large'),
    'CAG':   ('Conagra Brands Inc.',           'Consumer',     'large'),
    'TAP':   ('Molson Coors Beverage',         'Consumer',     'large'),
    'BUD':   ('Anheuser-Busch InBev',          'Consumer',     'large'),
    'STZ':   ('Constellation Brands',          'Consumer',     'large'),
    'DKNG':  ('DraftKings Inc.',               'Consumer',     'large'),
    'PENN':  ('PENN Entertainment',            'Consumer',     'large'),
    'CZR':   ('Caesars Entertainment',         'Consumer',     'large'),
    'HAS':   ('Hasbro Inc.',                   'Consumer',     'large'),
    'MAT':   ('Mattel Inc.',                   'Consumer',     'large'),
    'EBAY':  ('eBay Inc.',                     'Consumer',     'large'),
    'ETSY':  ('Etsy Inc.',                     'Consumer',     'large'),
    'W':     ('Wayfair Inc.',                  'Consumer',     'large'),
    'DASH':  ('DoorDash Inc.',                 'Consumer',     'large'),
    # Mid (additional)
    'PTVE':  ('Pactiv Evergreen Inc.',         'Consumer',     'mid'),
    'GPRE':  ('Green Plains Inc.',             'Consumer',     'mid'),
    'REVG':  ('REV Group Inc.',                'Consumer',     'mid'),
    'SWIM':  ('Latham Group Inc.',             'Consumer',     'mid'),
    'GIII':  ('G-III Apparel Group',           'Consumer',     'mid'),
    'PVH':   ('PVH Corp.',                     'Consumer',     'mid'),
    'HBI':   ('Hanesbrands Inc.',              'Consumer',     'mid'),
    'OXM':   ('Oxford Industries',             'Consumer',     'mid'),
    'VFC':   ('VF Corp.',                      'Consumer',     'mid'),
    'COLM':  ('Columbia Sportswear',           'Consumer',     'mid'),
    'CROX':  ('Crocs Inc.',                    'Consumer',     'mid'),
    'DECK':  ('Deckers Outdoor Corp.',         'Consumer',     'mid'),
    'SHOO':  ('Steven Madden Ltd.',            'Consumer',     'mid'),
    'SKX':   ('Skechers USA Inc.',             'Consumer',     'mid'),
    'HIBB':  ('Hibbett Inc.',                  'Consumer',     'mid'),
    'SBH2':  ('Sally Beauty Holdings II',      'Consumer',     'mid'),
    'NWSA':  ('News Corp.',                    'Consumer',     'mid'),
    'PARA':  ('Paramount Global',              'Consumer',     'mid'),
    'WBD':   ('Warner Bros. Discovery',        'Consumer',     'mid'),
    # Small (additional)
    'NXST':  ('Nexstar Media Group',           'Consumer',     'small'),
    'GTN':   ('Gray Television',               'Consumer',     'small'),
    'SSP':   ('E.W. Scripps Company',          'Consumer',     'small'),
    'MGAM':  ('Multimedia Games Holding',      'Consumer',     'small'),
    'PZZA':  ('Papa John\'s Intl.',            'Consumer',     'small'),
    'NATH':  ("Nathan's Famous",               'Consumer',     'small'),
    'WEN':   ("Wendy's Company",               'Consumer',     'small'),
    'JACK2': ('Jack in the Box II',            'Consumer',     'small'),
    'RADI':  ('Radius Global Infra.',          'Consumer',     'small'),
    'FWRG':  ('Four Winds Restaurant Group',   'Consumer',     'small'),
    'PTLO':  ('Portillo\'s Inc.',              'Consumer',     'small'),
    'TACO':  ('Del Taco Restaurants',          'Consumer',     'small'),
    'HAYW':  ('Hayward Holdings',              'Consumer',     'small'),
    'GMS':   ('GMS Inc.',                      'Consumer',     'small'),

    # ════════════════════ ENERGY (additional) ════════════════════
    # Large
    'WMB':   ('Williams Companies',            'Energy',       'large'),
    'KMI':   ('Kinder Morgan Inc.',            'Energy',       'large'),
    'ET':    ('Energy Transfer LP',            'Energy',       'large'),
    'EPD':   ('Enterprise Products Partners', 'Energy',       'large'),
    'MPLX':  ('MPLX LP',                       'Energy',       'large'),
    'PAA':   ('Plains All American Pipeline', 'Energy',       'large'),
    'OKE':   ('ONEOK Inc.',                    'Energy',       'large'),
    'LNG':   ('Cheniere Energy',               'Energy',       'large'),
    'AR':    ('Antero Resources',              'Energy',       'large'),
    'EQT':   ('EQT Corp.',                     'Energy',       'large'),
    'RRC':   ('Range Resources Corp.',         'Energy',       'large'),
    'CNX':   ('CNX Resources Corp.',           'Energy',       'large'),
    'SWN':   ('Southwestern Energy',           'Energy',       'large'),
    'BTU':   ('Peabody Energy Corp.',          'Energy',       'large'),
    'ARCH':  ('Arch Resources Inc.',           'Energy',       'large'),
    'CEIX':  ('CONSOL Energy Inc.',            'Energy',       'large'),
    # Mid (additional)
    'FANG':  ('Diamondback Energy',            'Energy',       'mid'),
    'BATL':  ('Battalion Oil Corp.',           'Energy',       'mid'),
    'TELL':  ('Tellurian Inc.',                'Energy',       'mid'),
    'PLPC':  ('Preformed Line Products',       'Energy',       'mid'),
    'SOC':   ('Sidus Space Inc.',              'Energy',       'mid'),
    'PTEN':  ('Patterson-UTI Energy',          'Energy',       'mid'),
    'NINE':  ('Nine Energy Service',           'Energy',       'mid'),
    'NR':    ('Newpark Resources',             'Energy',       'mid'),
    # Small (additional)
    'NRXP':  ('NRx Pharmaceuticals',          'Energy',       'small'),
    'MNRL':  ('Brigham Minerals',              'Energy',       'small'),
    'CPER':  ('United States Copper ETF',      'Energy',       'small'),
    'REI':   ('Ring Energy Inc.',              'Energy',       'small'),
    'KLXE':  ('KLX Energy Services',           'Energy',       'small'),
    'WTTR':  ('Select Water Solutions',        'Energy',       'small'),
    'PUMP':  ('ProPetro Holding Corp.',        'Energy',       'small'),

    # ════════════════════ INDUSTRIALS (additional) ════════════════════
    # Large
    'WM':    ('Waste Management Inc.',         'Industrials',  'large'),
    'RSG':   ('Republic Services Inc.',        'Industrials',  'large'),
    'CSX':   ('CSX Corp.',                     'Industrials',  'large'),
    'UNP':   ('Union Pacific Corp.',           'Industrials',  'large'),
    'NSC':   ('Norfolk Southern Corp.',        'Industrials',  'large'),
    'CP':    ('Canadian Pacific Kansas City', 'Industrials',  'large'),
    'CNI':   ('Canadian National Railway',     'Industrials',  'large'),
    'FDX':   ('FedEx Corp.',                   'Industrials',  'large'),
    'UPS':   ('United Parcel Service',         'Industrials',  'large'),
    'DAL':   ('Delta Air Lines',               'Industrials',  'large'),
    'UAL':   ('United Airlines Holdings',      'Industrials',  'large'),
    'AAL':   ('American Airlines Group',       'Industrials',  'large'),
    'LUV':   ('Southwest Airlines Co.',        'Industrials',  'large'),
    'ALK':   ('Alaska Air Group',              'Industrials',  'large'),
    'JBLU':  ('JetBlue Airways Corp.',         'Industrials',  'large'),
    'SAVE':  ('Spirit Airlines Inc.',          'Industrials',  'large'),
    'BLBD':  ('Blue Bird Corp.',               'Industrials',  'large'),
    'WKHS':  ('Workhorse Group',               'Industrials',  'large'),
    'XPO':   ('XPO Inc.',                      'Industrials',  'large'),
    'ODFL':  ('Old Dominion Freight',          'Industrials',  'large'),
    'SAIA':  ('Saia Inc.',                     'Industrials',  'large'),
    'ARCB':  ('ArcBest Corp.',                 'Industrials',  'large'),
    'HTLD':  ('Heartland Express',             'Industrials',  'large'),
    'WERN':  ('Werner Enterprises',            'Industrials',  'large'),
    'KNX':   ('Knight-Swift Transportation',  'Industrials',  'large'),
    'CHRW':  ('C.H. Robinson Worldwide',       'Industrials',  'large'),
    'EXPD':  ('Expeditors Intl. of WA',        'Industrials',  'large'),
    # Mid (additional)
    'GNRC':  ('Generac Holdings',              'Industrials',  'mid'),
    'REXR':  ('Rexford Industrial Realty',     'Industrials',  'mid'),
    'TREX':  ('Trex Company Inc.',             'Industrials',  'mid'),
    'AZEK':  ('AZEK Company Inc.',             'Industrials',  'mid'),
    'FTDR':  ('Frontdoor Inc.',                'Industrials',  'mid'),
    'HAFC':  ('Hanmi Financial Corp.',         'Industrials',  'mid'),
    'SPB':   ('Spectrum Brands Holdings',      'Industrials',  'mid'),
    'WLKP':  ('Westlake Chemical Partners',    'Industrials',  'mid'),
    'GFF':   ('Griffon Corp.',                 'Industrials',  'mid'),
    'NVT':   ('nVent Electric plc',            'Industrials',  'mid'),
    'IIVI':  ('II-VI Inc.',                    'Industrials',  'mid'),
    'PLXS':  ('Plexus Corp.',                  'Industrials',  'mid'),
    # Small (additional)
    'HNI':   ('HNI Corp.',                     'Industrials',  'small'),
    'JOUT':  ('Johnson Outdoors',              'Industrials',  'small'),
    'TWIN':  ('Twin Disc Inc.',                'Industrials',  'small'),
    'FELE':  ('Franklin Electric Co.',         'Industrials',  'small'),
    'LAWS':  ('Lawson Products Inc.',          'Industrials',  'small'),
    'KBAL':  ('Kimball International',         'Industrials',  'small'),
    'FLXS':  ('Flexsteel Industries',          'Industrials',  'small'),
    'MLR':   ('Miller Industries Inc.',        'Industrials',  'small'),
}

STOCK_META = {k: {'name': v[0], 'sector': v[1], 'cap': v[2]} for k, v in _RAW.items()}

# Always-visible ticker tape symbols (most liquid)
TICKER_TAPE_SYMS = ['AAPL','MSFT','NVDA','GOOGL','AMZN','META','TSLA','JPM',
                    'V','XOM','UNH','AVGO','LLY','MA','AMD','NFLX','PLTR','CRWD']

INDEX_SYMBOLS = ['^GSPC', '^IXIC', '^DJI', '^VIX']
INDEX_NAMES   = {'^GSPC': 'S&P 500', '^IXIC': 'NASDAQ', '^DJI': 'DOW', '^VIX': 'VIX'}
CAP_TIER_MAP  = {'Mega (>$200B)': 'mega', 'Large ($10–200B)': 'large',
                 'Mid ($2–10B)': 'mid',   'Small (<$2B)': 'small'}

# ── Quote cache (5 min TTL) ─────────────────────────────────────────────────
_cache = {}   # sym → {price, prev, fetchedAt}
_cache_time = 0
CACHE_TTL = 300

def fetch_one(sym):
    """Fetch a single symbol via yfinance Ticker.history() — reliable on cloud."""
    try:
        tk = yf.Ticker(sym)
        hist = tk.history(period='5d', interval='1d')
        close = hist['Close'].dropna()
        if close.empty:
            return None
        price = round(float(close.iloc[-1]), 2)
        prev  = round(float(close.iloc[-2]), 2) if len(close) >= 2 else price
        return (price, prev)
    except Exception as e:
        print(f"fetch_one error {sym}: {e}")
        return None

def batch_fetch(symbols):
    """Fetch symbols in parallel using Ticker.history() — cloud-safe."""
    result = {}
    if not symbols:
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futures = {ex.submit(fetch_one, sym): sym for sym in symbols}
        for future in concurrent.futures.as_completed(futures, timeout=45):
            sym = futures[future]
            try:
                val = future.result()
                if val:
                    result[sym] = val
            except Exception as e:
                print(f"batch_fetch future error {sym}: {e}")
    print(f"batch_fetch: got {len(result)}/{len(symbols)} symbols")
    return result

def get_quotes_for(symbols):
    """Return quote dicts for a list of symbols, using cache where fresh."""
    now = time.time()
    stale = [s for s in symbols if s not in _cache or now - _cache.get(f'{s}_t', 0) > CACHE_TTL]

    if stale:
        fetched = batch_fetch(stale)
        ts = datetime.utcnow().strftime('%H:%M UTC')
        for sym, (price, prev) in fetched.items():
            chg = round(price - prev, 2)
            pct = round((chg / prev) * 100, 2) if prev else 0
            meta = STOCK_META.get(sym, {'name': sym, 'sector': 'Equity', 'cap': 'large'})
            _cache[sym] = {
                'symbol': sym, 'name': meta['name'], 'sector': meta['sector'],
                'cap': meta['cap'], 'price': price, 'change': chg,
                'changePct': pct, 'up': pct >= 0, 'fetchedAt': ts
            }
            _cache[f'{sym}_t'] = now

    return [_cache[s] for s in symbols if s in _cache and _cache[s].get('price', 0) > 0]

def _warm_cache():
    """Background thread: pre-fetch top stocks so first request is fast."""
    import threading
    def _run():
        time.sleep(8)  # let gunicorn finish booting first
        print("⏳ Warming cache with top stocks...")
        top = TICKER_TAPE_SYMS + ['BAC','JPM','GS','XOM','CVX','UNH','LLY','MRK',
                                   'AMZN','TSLA','SBUX','NKE','HD','WMT','COST']
        fetched = batch_fetch(list(dict.fromkeys(top)))  # dedupe
        ts = datetime.utcnow().strftime('%H:%M UTC')
        now = time.time()
        for sym, (price, prev) in fetched.items():
            chg = round(price - prev, 2)
            pct = round((chg / prev) * 100, 2) if prev else 0
            meta = STOCK_META.get(sym, {'name': sym, 'sector': 'Equity', 'cap': 'large'})
            _cache[sym] = {
                'symbol': sym, 'name': meta['name'], 'sector': meta['sector'],
                'cap': meta['cap'], 'price': price, 'change': chg,
                'changePct': pct, 'up': pct >= 0, 'fetchedAt': ts
            }
            _cache[f'{sym}_t'] = now
        print(f"✅ Cache warmed: {len(fetched)} symbols ready")
    threading.Thread(target=_run, daemon=True).start()

_warm_cache()

# ── Serve frontend ─────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('public', 'index.html')

# ── Ticker tape (always top 18) ────────────────────────────────────────────
@app.route('/api/ticker')
def get_ticker():
    return jsonify(get_quotes_for(TICKER_TAPE_SYMS))

# ── Quotes filtered by sector+cap ─────────────────────────────────────────
@app.route('/api/quotes')
def get_quotes():
    sector   = request.args.get('sector', 'All').strip()
    cap_filt = request.args.get('cap', 'All').strip()
    target_cap = CAP_TIER_MAP.get(cap_filt)

    syms = [s for s, m in STOCK_META.items()
            if (sector in ('All', '') or m['sector'].lower() == sector.lower())
            and (not target_cap or m['cap'] == target_cap)]

    # Limit to 50 per request to avoid cloud timeouts
    syms = syms[:50]
    quotes = get_quotes_for(syms)

    if not quotes:
        return jsonify({'loading': True, 'message': 'Prices are loading — please wait 30 seconds and try again.'})
    return jsonify(quotes)

# ── Market indices ─────────────────────────────────────────────────────────
@app.route('/api/indices')
def get_indices():
    result = []
    for sym in INDEX_SYMBOLS:
        val = fetch_one(sym)
        if val:
            price, prev = val
            pct = round(((price - prev) / prev) * 100, 2) if prev else 0
            result.append({'symbol': sym, 'name': INDEX_NAMES.get(sym, sym),
                           'price': price, 'changePct': pct, 'up': pct >= 0})
        else:
            result.append({'symbol': sym, 'name': INDEX_NAMES.get(sym, sym),
                           'price': None, 'changePct': 0, 'up': True})
    return jsonify(result)

# ── News feed ──────────────────────────────────────────────────────────────
@app.route('/api/news')
def get_news():
    api_key = os.environ.get('NEWS_API_KEY', '')
    if not api_key:
        return jsonify({'articles': [], 'fallback': True})
    try:
        r = requests.get('https://newsapi.org/v2/everything', timeout=8, params={
            'q': 'stock market finance earnings', 'sortBy': 'publishedAt',
            'pageSize': 15, 'language': 'en', 'apiKey': api_key
        })
        articles = [{'source': a.get('source', {}).get('name', ''),
                     'headline': a.get('title', ''),
                     'time': a.get('publishedAt', '')[:10]}
                    for a in r.json().get('articles', [])]
        return jsonify({'articles': articles})
    except Exception as e:
        return jsonify({'error': str(e), 'articles': []}), 500

# ── Stock universe metadata (for frontend awareness) ──────────────────────
@app.route('/api/universe')
def get_universe():
    from collections import Counter
    caps  = Counter(v['cap']    for v in STOCK_META.values())
    secs  = Counter(v['sector'] for v in STOCK_META.values())
    return jsonify({'total': len(STOCK_META), 'byCap': dict(caps), 'bySector': dict(secs)})

# ── Fear & Greed Index (alternative.me — free, no key) ────────────────────
_fg_cache = {'data': None, 'ts': 0}
@app.route('/api/feargreed')
def get_fear_greed():
    now = time.time()
    if _fg_cache['data'] and now - _fg_cache['ts'] < 3600:  # cache 1hr
        return jsonify(_fg_cache['data'])
    try:
        r = requests.get('https://api.alternative.me/fng/?limit=7',
                         timeout=8, headers={'User-Agent': 'Mozilla/5.0'})
        items = r.json().get('data', [])
        if not items:
            raise ValueError('no data')
        current = items[0]
        score = int(current['value'])
        label = current['value_classification']
        history = [{'score': int(x['value']), 'label': x['value_classification']} for x in items]
        result = {'score': score, 'label': label, 'history': history}
        _fg_cache['data'] = result
        _fg_cache['ts'] = now
        return jsonify(result)
    except Exception as e:
        print(f"Fear & Greed error: {e}")
        return jsonify({'score': None, 'label': 'Unavailable', 'history': []})

# ── Finnhub real-time quote + company news (free key at finnhub.io) ────────
@app.route('/api/finnhub/quote')
def finnhub_quote():
    token = os.environ.get('FINNHUB_API_KEY', '')
    if not token:
        return jsonify({'error': 'No FINNHUB_API_KEY set'}), 400
    sym = request.args.get('symbol', 'AAPL').upper()
    try:
        r = requests.get(f'https://finnhub.io/api/v1/quote?symbol={sym}&token={token}', timeout=8)
        d = r.json()
        return jsonify({'symbol': sym, 'price': d.get('c'), 'change': d.get('d'),
                        'changePct': d.get('dp'), 'prevClose': d.get('pc'),
                        'high': d.get('h'), 'low': d.get('l'), 'open': d.get('o')})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/finnhub/news')
def finnhub_news():
    token = os.environ.get('FINNHUB_API_KEY', '')
    if not token:
        return jsonify({'articles': [], 'error': 'No FINNHUB_API_KEY'})
    sym = request.args.get('symbol', '')
    from datetime import date, timedelta
    today = date.today().isoformat()
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    try:
        url = f'https://finnhub.io/api/v1/company-news?symbol={sym}&from={week_ago}&to={today}&token={token}'
        r = requests.get(url, timeout=8)
        items = r.json()[:5]
        articles = [{'headline': x.get('headline',''), 'source': x.get('source',''),
                     'url': x.get('url',''), 'summary': x.get('summary','')[:200]}
                    for x in items if x.get('headline')]
        return jsonify({'articles': articles, 'symbol': sym})
    except Exception as e:
        return jsonify({'articles': [], 'error': str(e)})

@app.route('/api/finnhub/sentiment')
def finnhub_sentiment():
    token = os.environ.get('FINNHUB_API_KEY', '')
    if not token:
        return jsonify({'error': 'No FINNHUB_API_KEY'})
    sym = request.args.get('symbol', 'AAPL').upper()
    try:
        r = requests.get(f'https://finnhub.io/api/v1/news-sentiment?symbol={sym}&token={token}', timeout=8)
        d = r.json()
        return jsonify({'symbol': sym,
                        'bullish': d.get('sentiment', {}).get('bullishPercent'),
                        'bearish': d.get('sentiment', {}).get('bearishPercent'),
                        'buzz': d.get('buzz', {}).get('buzz'),
                        'articlesInLastWeek': d.get('buzz', {}).get('articlesInLastWeek')})
    except Exception as e:
        return jsonify({'error': str(e)})

# ── AI Analysis ────────────────────────────────────────────────────────────
@app.route('/api/analyze', methods=['POST'])
def analyze():
    api_key = os.environ.get('ANTHROPIC_API_KEY', '')
    if not api_key:
        return jsonify({'error': 'ANTHROPIC_API_KEY not set'}), 400

    body    = request.get_json()
    quotes  = body.get('quotes', [])
    filters = body.get('filters', {})
    news    = body.get('news', [])

    sector    = (filters.get('sector')    or 'All').strip()
    cap_filt  = (filters.get('cap')       or 'All').strip()
    risk      = int(filters.get('riskLevel', 3))
    horizon   = (filters.get('horizon')   or '1–4 weeks').strip()
    min_ret   = (filters.get('minReturn') or '+5%').strip()

    # Strict filter
    pool = [q for q in quotes if q.get('price', 0) > 0]
    if sector not in ('All', ''):
        pool = [q for q in pool if q.get('sector', '').lower() == sector.lower()]
    target_cap = CAP_TIER_MAP.get(cap_filt)
    if target_cap:
        pool = [q for q in pool if q.get('cap', '') == target_cap]

    if not pool:
        return jsonify({'error': f'No stocks match Sector: {sector} + Cap: {cap_filt}. Try broadening your filters.'}), 200

    # Risk sorting
    if risk <= 2:
        pref = [q for q in pool if q.get('sector') in ('Finance', 'Healthcare', 'Industrials')]
        if len(pref) >= 3: pool = pref
    elif risk >= 4:
        pref = [q for q in pool if q.get('sector') in ('Technology', 'Consumer', 'Energy')]
        if len(pref) >= 3: pool = pref

    pool = pool[:15]

    quotes_text = '\n'.join(
        f"{q['symbol']} ({q.get('sector','?')} / {q.get('cap','?')} cap): "
        f"${q['price']} ({'+' if q['up'] else ''}{q['changePct']}%) — {q.get('name','')}"
        for q in pool
    )
    news_text = '\n'.join(a['headline'] for a in news[:8]) or 'No live news.'

    prompt = f"""You are an expert stock market analyst. STRICT filters apply — do not deviate.

FILTERS:
- Sector: {sector}  |  Cap tier: {cap_filt}  |  Horizon: {horizon}
- Min return: {min_ret}  |  Risk tolerance: {risk}/5

CANDIDATE STOCKS (already filtered — pick ONLY from this list):
{quotes_text}

NEWS: {news_text}

DATE: {datetime.utcnow().strftime('%A %d %B %Y')}

Pick the best 3–5 stocks. Score 0-100. Be honest about speculative small-caps.

Return ONLY valid JSON:
{{
  "summary": "2-3 sentences about {sector} sector {cap_filt} cap opportunities today",
  "sentiment": "bullish|neutral|bearish",
  "sentimentPct": 65,
  "picks": [
    {{
      "ticker": "SYMBOL",
      "sector": "{sector}",
      "score": 85,
      "reasoning": "one sentence with today's price and {horizon} rationale",
      "catalysts": [
        {{"title": "Title", "desc": "2-3 sentences specific to today"}},
        {{"title": "Title", "desc": "2-3 sentences"}},
        {{"title": "Title", "desc": "2-3 sentences"}}
      ],
      "signals": [
        {{"icon": "📊", "text": "technical"}},
        {{"icon": "📰", "text": "news"}},
        {{"icon": "💹", "text": "momentum"}},
        {{"icon": "🔬", "text": "fundamental"}}
      ]
    }}
  ]
}}"""

    try:
        client  = Anthropic(api_key=api_key)
        message = client.messages.create(
            model='claude-sonnet-4-6', max_tokens=3500,
            messages=[{'role': 'user', 'content': prompt}]
        )
        text = message.content[0].text.strip()
        if text.startswith('```'):
            text = text.split('\n', 1)[1].rsplit('```', 1)[0]
        return jsonify(json.loads(text))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Agent System ────────────────────────────────────────────────────────────
try:
    from agents import create_and_start_agents
    _NEWS_API_KEY = os.environ.get('NEWS_API_KEY', '')
    _AGENTS = create_and_start_agents(news_api_key=_NEWS_API_KEY)
    print('🤖 Background agents started')
except Exception as _ae:
    _AGENTS = {}
    print(f'⚠️  Agents failed to start: {_ae}')

@app.route('/api/agents/status')
def agents_status():
    return jsonify({k: v.to_dict() for k, v in _AGENTS.items()})

@app.route('/api/agents/news')
def agents_news():
    ag = _AGENTS.get('news')
    if not ag:
        return jsonify({'error': 'News agent not running'}), 503
    return jsonify(ag.to_dict())

@app.route('/api/agents/commodities')
def agents_commodities():
    ag = _AGENTS.get('commodities')
    if not ag:
        return jsonify({'error': 'Commodities agent not running'}), 503
    return jsonify(ag.to_dict())

@app.route('/api/agents/scanner')
def agents_scanner():
    ag = _AGENTS.get('scanner')
    if not ag:
        return jsonify({'error': 'Scanner agent not running'}), 503
    return jsonify(ag.to_dict())

if __name__ == '__main__':
    total = len(STOCK_META)
    from collections import Counter
    caps = Counter(v['cap'] for v in STOCK_META.values())
    print(f'\n🚀 StockAI server starting...')
    print(f'📊 {total} stocks: {dict(caps)}')
    print(f'📡 http://localhost:3000\n')
    app.run(port=3000, debug=False)
