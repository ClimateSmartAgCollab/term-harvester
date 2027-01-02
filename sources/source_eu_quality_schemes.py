"""EU food quality schemes (EU_FOOD_QUALITY_SCHEMES) source for term_harvester.py.

The European Union's quality schemes and quality labelling terms for food,
wine and spirit drinks, as enumerations:

    EU_Food_Quality_Scheme  the schemes and labelling terms themselves,
                            written into this module (SCHEMES):
        Geographical indications
            PDO   protected designation of origin
            PGI   protected geographical indication
            GI    geographical indication (spirit drinks and aromatised
                  wines, now registered as PGIs)
        Traditional specialities
            TSG   traditional speciality guaranteed
        Optional quality terms
            mountain product, product of island farming
        Outermost regions
            the outermost regions' logo and the nine outermost regions
        Organic production
            the EU organic logo, organic terms in the sales description or
            only in the list of ingredients, in-conversion products, and the
            place-of-farming indications EU Agriculture, non-EU Agriculture,
            EU/non-EU Agriculture
    EU_National_Quality_Term  a cluster per EU member state: its
                            languages' names for PDO, PGI, TSG (and mountain
                            product) with exact mappings to the EU scheme,
                            and, for FR, IT, ES, DE, AT, PT, GR, its own
                            designations (wine traditional terms, Prädikate,
                            Label Rouge, PAT, ...) with broad mappings
                            (LANG_SCHEME_NAMES, MEMBER_STATES, NATIONAL_TERMS)
    EU_PDO, EU_PGI, EU_TSG  the names registered under each scheme in
                            eAmbrosia, the Union register of geographical
                            indications (European Commission, DG AGRI);
                            GI names go in EU_PGI.

Legal basis (see_also of the values; EUR-Lex ELI addresses in LAW):
    Regulation (EU) 2024/1143 (geographical indications for wine, spirit
    drinks and agricultural products, traditional specialities guaranteed
    and optional quality terms), which took over from Regulation (EU)
    No 1151/2012; Regulation (EU) No 1308/2013 (wine); Regulation (EU)
    2019/787 (spirit drinks); Regulation (EU) No 251/2014 (aromatised wine
    products); Delegated Regulation (EU) No 665/2014 (mountain product);
    Regulation (EU) No 228/2013 (outermost regions); Regulation (EU)
    2018/848 (organic production and labelling).  The descriptions in
    SCHEMES are Term Harvester's own summaries of those texts.

Register data: eAmbrosia's public API (no key), read by -a / -f into
sources/{key}.zip (one JSON file per download or saved file):

    v2  https://webgate.ec.europa.eu/eambrosia-api/api/geographical-indications?size=1000&page=0
        {"content": [...], "totalPages": n, ...}; record fields
        giIdentifier, protectedNames, transcriptions, giType, productType,
        countries, thirdCountry, removedFlag, cnClassification,
        legalInstrument, modificationDateTime,
        registration {fileNumber, status, registrationDate, ...}
    v1  https://webgate.ec.europa.eu/eambrosia-api/api/v1/geographical-indications?lang=en
        a list; fileNumber, status, euProtectionDate, productCategories,
        modificationDate at the top of the record

Both shapes are read (and EUIPO GIview's resultRecords/basicData); records of
several files are merged by giIdentifier, the most recently modified one
winning.  -f downloads both versions, since TSGs may be in only one of them.

Register values:

    key            eambrosia:<giIdentifier> (eambrosia:EUGI00000001005);
                   the prefix is the register's page for one name
    title          the protected name(s), joined by " / " as the register
                   shows them
    aliases        each protected name, when there are several, and their
                   transcriptions into the Latin alphabet
    is_a           "<Country> - <product type>" under "<Country>" (keyed by
                   name; "Several countries" and "Country not given" last).
                   group_by: product gives product type (Food, Wine, Spirit
                   drink, Aromatised wine) > for food, the product category
                   the register gives, else the Combined Nomenclature (CN)
                   chapter of its first CN code; for wine and drinks, the
                   country
    status         obsolete when the register shows it cancelled or removed
    broad_mappings the scheme (eu_quality_scheme:PDO, :PGI, :GI, :TSG)
    see_also       the EUR-Lex address of the act that registered it
    annotations    eambrosia_file_number, eu_gi_type, eu_product_type,
                   countries (ISO 3166-1 alpha-2), third_country (true only),
                   registration_date, cn_codes, eu_product_category,
                   eambrosia_status (when not REGISTERED)

Applications not yet registered (APPLIED, PUBLISHED) are left out unless the
entry sets pending: true; REJECTED names are always left out.

No value has a meaning: none of these is an OBO Foundry term.

Entry options:
    enums:          which enums to write (default all five)
    group_by:       country (default) or product
    product_types:  register product types to keep (default all)
    tsg_ids:        EUGI identifiers that -f fetches one by one from the
                    v2 detail endpoint, since the list endpoints (both
                    versions, 2027-01-02) leave TSGs out
    pending:        true keeps applications not yet registered
    groups:         false writes the register enums flat
    prefixes:       overrides eu_quality_scheme: (a stub) and the others

Public API used by term_harvester.py:
    process_eu_quality_schemes_source(key, source, config_file=MENU_CONFIG,
                                      locales=None)
    fetch_eu_quality_schemes_source(key, source, config_file=MENU_CONFIG)
    match_eu_quality_schemes(url, config_file=MENU_CONFIG)
"""

import datetime
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

import yaml

from source_utils import (
    BROWSER_HEADERS,
    IndentedDumper,
    MENU_CONFIG,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "EU_FOOD_QUALITY_SCHEMES"
DEFAULT_KEY = "EU_FOOD_QUALITY_SCHEMES"
SHORTHANDS = {"EU_FOOD_QUALITY_SCHEMES", "EU_QUALITY_SCHEMES", "EAMBROSIA",
              "EU_FOOD_DESIGNATIONS"}

API_BASE = "https://webgate.ec.europa.eu/eambrosia-api/api"
API_V2 = API_BASE + "/geographical-indications"
API_V1 = API_BASE + "/v1/geographical-indications?lang=en"
PAGE_SIZE = 2000    # the API's largest page (2027-01-02)
API_DETAIL = API_BASE + "/v2/geographical-indications/"
REGISTER_PAGE = ("https://ec.europa.eu/agriculture/eambrosia/"
                 "geographical-indications-register/")
DETAIL_PREFIX = REGISTER_PAGE + "details/"
SCHEMES_PAGE = ("https://agriculture.ec.europa.eu/farming/"
                "geographical-indications-and-quality-schemes/"
                "geographical-indications-and-quality-schemes-explained_en")

# STUB: the schemes have no web page each, so eu_quality_scheme: is a stub
# prefix under this repository, as NOVA's and INFOODS's are, until one is
# chosen (or the entry's prefixes: eu_quality_scheme: overrides it).
STUB = "https://github.com/ClimateSmartAgCollab/term-harvester/"
SCHEME_PREFIX = STUB + "EU_FOOD_QUALITY_SCHEMES/"
NATIONAL_PREFIX = STUB + "EU_FOOD_QUALITY_SCHEMES/national/"
OFF_LABELS_PREFIX = "https://world.openfoodfacts.org/label/"
WD_PREFIX = "http://www.wikidata.org/entity/"
PREFIXES = {
    "eambrosia": DETAIL_PREFIX,
    "eu_quality_scheme": SCHEME_PREFIX,
    "eu_national_term": NATIONAL_PREFIX,
    "off_labels": OFF_LABELS_PREFIX,
    "wd": WD_PREFIX,
}

SCHEME_ENUM = "EU_Food_Quality_Scheme"
NATIONAL_ENUM = "EU_National_Quality_Term"
REGISTER_ENUMS = {"PDO": "EU_PDO", "PGI": "EU_PGI", "GI": "EU_PGI",
                  "TSG": "EU_TSG"}
ENUM_ORDER = [SCHEME_ENUM, NATIONAL_ENUM, "EU_PDO", "EU_PGI", "EU_TSG"]

LAW = {
    "2024/1143": "https://eur-lex.europa.eu/eli/reg/2024/1143/oj",
    "1151/2012": "https://eur-lex.europa.eu/eli/reg/2012/1151/oj",
    "1308/2013": "https://eur-lex.europa.eu/eli/reg/2013/1308/oj",
    "2019/787": "https://eur-lex.europa.eu/eli/reg/2019/787/oj",
    "251/2014": "https://eur-lex.europa.eu/eli/reg/2014/251/oj",
    "665/2014": "https://eur-lex.europa.eu/eli/reg_del/2014/665/oj",
    "228/2013": "https://eur-lex.europa.eu/eli/reg/2013/228/oj",
    "2018/848": "https://eur-lex.europa.eu/eli/reg/2018/848/oj",
}

_DESCRIPTION = (
    "EU food quality schemes: the European Union's protected designations "
    "of origin (PDO), protected geographical indications (PGI, and GI for "
    "spirit drinks), traditional specialities guaranteed (TSG), optional "
    "quality terms (mountain product, product of island farming), the "
    "outermost regions' logo and organic labelling terms, with the names "
    "registered in eAmbrosia, the Union register of geographical "
    "indications.")

_LICENCE = (
    "Register data from eAmbrosia, the Union register of geographical "
    "indications (European Commission, DG AGRI), reused under the "
    "Commission's reuse policy (Decision 2011/833/EU; CC BY 4.0). Scheme "
    "descriptions written for Term Harvester from the EU regulations cited "
    "in see_also.")

# ---------------------------------------------------------------------------
# The schemes and labelling terms (EU_Food_Quality_Scheme), in tree order.
# key: local part of eu_quality_scheme:; parent: another key or None.
# ---------------------------------------------------------------------------

SCHEMES = [
    {"key": "geographical_indication", "parent": None,
     "title": "EU geographical indication",
     "aliases": ["Geographical indications (EU quality scheme)"],
     "description": (
         "Names registered in the Union register because the product's "
         "quality, reputation or other characteristics are linked to where "
         "it is made. Covers agricultural products and foodstuffs, wine, "
         "spirit drinks and aromatised wine products."),
     "see_also": ["2024/1143"]},
    {"key": "PDO", "parent": "geographical_indication",
     "title": "Protected designation of origin",
     "aliases": ["PDO"],
     "description": (
         "A registered name for a product that originates in a specific "
         "place, region or, in exceptional cases, country; whose quality or "
         "characteristics are essentially or exclusively due to that "
         "geographical environment, with its natural and human factors; and "
         "whose production steps all take place in the defined area (for "
         "wine, the grapes come exclusively from it). The strongest link to "
         "origin of the EU schemes."),
     "exact": ["off_labels:pdo", "wd:Q13439060"],
     "see_also": ["2024/1143", "1308/2013"]},
    {"key": "PGI", "parent": "geographical_indication",
     "title": "Protected geographical indication",
     "aliases": ["PGI"],
     "description": (
         "A registered name for a product that originates in a specific "
         "place, region or country, whose given quality, reputation or other "
         "characteristic is essentially attributable to that origin, and of "
         "which at least one production step takes place in the defined area "
         "(for wine, at least 85 % of the grapes come from it). Used for "
         "foods and wines, and for spirit drinks, whose geographical "
         "indications eAmbrosia now registers as PGIs."),
     "exact": ["off_labels:pgi", "wd:Q13533432"],
     "see_also": ["2024/1143", "1308/2013"]},
    {"key": "GI", "parent": "geographical_indication",
     "title": "Geographical indication (spirit drinks and aromatised wines)",
     "aliases": ["GI"],
     "description": (
         "The name used for geographical indications of spirit drinks "
         "(Regulation (EU) 2019/787) and of aromatised wine products "
         "(Regulation (EU) No 251/2014): a name identifying the drink as "
         "originating in a country, region or locality where a given "
         "quality, reputation or other characteristic is essentially "
         "attributable to its geographical origin. eAmbrosia now lists these "
         "names as PGIs, and they are in EU_PGI."),
     "see_also": ["2019/787", "251/2014", "2024/1143"]},
    {"key": "traditional_speciality", "parent": None,
     "title": "EU traditional speciality",
     "description": (
         "Names registered in the Union register because the product is "
         "traditional, whatever its geographical origin."),
     "see_also": ["2024/1143"]},
    {"key": "TSG", "parent": "traditional_speciality",
     "title": "Traditional speciality guaranteed",
     "aliases": ["TSG"],
     "description": (
         "A registered name for a specific product or foodstuff that results "
         "from a mode of production, processing or composition corresponding "
         "to traditional practice, or is made from raw materials or "
         "ingredients that are traditionally used. Traditional means in "
         "proven use on the domestic market for at least 30 years. It "
         "protects the traditional recipe or method, not a geographical "
         "origin, so the product may be made anywhere under the registered "
         "specification."),
     "exact": ["off_labels:tsg", "wd:Q2751813"],
     "see_also": ["2024/1143", "1151/2012"]},
    {"key": "optional_quality_term", "parent": None,
     "title": "EU optional quality term",
     "description": (
         "Terms reserved by EU law for products with a characteristic or "
         "attribute adding value, used on the label without registration of "
         "the product, under conditions set by the Commission."),
     "see_also": ["2024/1143", "1151/2012"]},
    {"key": "mountain_product", "parent": "optional_quality_term",
     "title": "Mountain product",
     "description": (
         "Optional quality term for products of animal or plant origin whose "
         "raw materials come from mountain areas and, for processed "
         "products, whose processing also takes place there. Delegated "
         "Regulation (EU) No 665/2014 sets the conditions: animals reared "
         "for at least the last two thirds of their life in mountain areas "
         "(transhumant animals for at least a quarter of their life on "
         "mountain pastures), plants grown there, bee products from nectar "
         "and pollen gathered only there, and some processing, such as "
         "slaughter, cutting, boning or milk processing, allowed outside "
         "within 30 km of the area's border."),
     "see_also": ["1151/2012", "665/2014", "2024/1143"]},
    {"key": "product_of_island_farming", "parent": "optional_quality_term",
     "title": "Product of island farming",
     "description": (
         "Optional quality term reserved for products of plant or animal "
         "origin whose raw materials come from islands and, for processed "
         "products, whose processing takes place on islands where this "
         "substantially affects their characteristics. The conditions for "
         "its use are to be set by delegated act."),
     "see_also": ["1151/2012", "2024/1143"]},
    {"key": "outermost_region", "parent": None,
     "title": "EU outermost regions",
     "description": (
         "The EU's outermost regions (Article 349 of the Treaty on the "
         "Functioning of the European Union), whose quality agricultural "
         "products may carry a graphic symbol of their own."),
     "see_also": ["228/2013"]},
    {"key": "outermost_regions_logo", "parent": "outermost_region",
     "title": "Outermost regions logo",
     "aliases": ["RUP logo",
                 "Graphic symbol for quality agricultural products specific "
                 "to the outermost regions"],
     "description": (
         "Graphic symbol created by Regulation (EU) No 228/2013 (Article 21) "
         "to make quality agricultural products of the outermost regions, "
         "raw or processed, better known; used under conditions set by the "
         "Commission on the proposal of the regions' organisations."),
     "see_also": ["228/2013"]},
    {"key": "outermost_region_guadeloupe", "parent": "outermost_region",
     "title": "Guadeloupe", "annotations": {"country": "FR"}},
    {"key": "outermost_region_french_guiana", "parent": "outermost_region",
     "title": "French Guiana", "annotations": {"country": "FR"}},
    {"key": "outermost_region_martinique", "parent": "outermost_region",
     "title": "Martinique", "annotations": {"country": "FR"}},
    {"key": "outermost_region_mayotte", "parent": "outermost_region",
     "title": "Mayotte", "annotations": {"country": "FR"}},
    {"key": "outermost_region_reunion", "parent": "outermost_region",
     "title": "Réunion", "annotations": {"country": "FR"}},
    {"key": "outermost_region_saint_martin", "parent": "outermost_region",
     "title": "Saint-Martin", "annotations": {"country": "FR"}},
    {"key": "outermost_region_azores", "parent": "outermost_region",
     "title": "Azores", "annotations": {"country": "PT"}},
    {"key": "outermost_region_madeira", "parent": "outermost_region",
     "title": "Madeira", "annotations": {"country": "PT"}},
    {"key": "outermost_region_canary_islands", "parent": "outermost_region",
     "title": "Canary Islands", "annotations": {"country": "ES"}},
    {"key": "organic_production", "parent": None,
     "title": "EU organic production labelling",
     "description": (
         "Labelling terms and the logo for products of organic production "
         "under Regulation (EU) 2018/848."),
     "see_also": ["2018/848"]},
    {"key": "eu_organic_logo", "parent": "organic_production",
     "title": "EU organic production logo",
     "aliases": ["EU organic logo", "Euro-leaf"],
     "description": (
         "The organic production logo of the European Union (Article 33, "
         "Annex V), required on prepacked organic food produced in the EU "
         "and optional on other organic products; it may be used only on "
         "products that meet the organic rules, and never on in-conversion "
         "products. An indication of where the agricultural raw materials "
         "were farmed goes with it."),
     "exact": ["off_labels:eu-organic"],
     "close": ["wd:Q380448"],
     "see_also": ["2018/848"]},
    {"key": "organic_sales_description", "parent": "organic_production",
     "title": "Organic terms in the sales description",
     "description": (
         "Terms referring to organic production (\"organic\", \"bio\", "
         "\"eco\" and their equivalents in Annex IV) used in the sales "
         "description of a product. For processed food, allowed when at "
         "least 95 % by weight of its agricultural ingredients are organic "
         "(Article 30(5)(a))."),
     "close": ["off_labels:organic"],
     "see_also": ["2018/848"]},
    {"key": "organic_ingredients_list", "parent": "organic_production",
     "title": "Organic terms only in the list of ingredients",
     "description": (
         "Processed food with less than 95 % organic agricultural "
         "ingredients may name organic production only for the organic "
         "ingredients in its list of ingredients, with the total percentage "
         "of organic ingredients (Article 30(5)(b)); it may not carry the "
         "EU organic logo."),
     "see_also": ["2018/848"]},
    {"key": "in_conversion_product", "parent": "organic_production",
     "title": "In-conversion product",
     "aliases": ["in-conversion"],
     "description": (
         "Term for plant reproductive material, and food and feed of plant "
         "origin with one agricultural crop ingredient, produced during the "
         "conversion from conventional to organic production, once a "
         "conversion period of at least 12 months before harvest has been "
         "completed (Article 30(3)). In-conversion products may not carry "
         "the EU organic logo."),
     "see_also": ["2018/848"]},
    {"key": "place_of_farming", "parent": "organic_production",
     "title": "Indication of the place of farming",
     "description": (
         "Indication, in the same visual field as the EU organic logo, of "
         "where the agricultural raw materials of the product were farmed "
         "(Article 32(2)). A country, or a country and region, may replace "
         "or supplement it when all the raw materials were farmed there; "
         "small quantities of raw materials, up to 5 % of their total "
         "weight, may be disregarded."),
     "see_also": ["2018/848"]},
    {"key": "eu_agriculture", "parent": "place_of_farming",
     "title": "EU Agriculture",
     "description": "The agricultural raw materials were farmed in the Union.",
     "exact": ["off_labels:eu-agriculture"],
     "see_also": ["2018/848"]},
    {"key": "non_eu_agriculture", "parent": "place_of_farming",
     "title": "non-EU Agriculture",
     "description": ("The agricultural raw materials were farmed in third "
                     "countries."),
     "exact": ["off_labels:non-eu-agriculture"],
     "see_also": ["2018/848"]},
    {"key": "eu_non_eu_agriculture", "parent": "place_of_farming",
     "title": "EU/non-EU Agriculture",
     "description": ("Part of the agricultural raw materials was farmed in "
                     "the Union and part in third countries."),
     "exact": ["off_labels:eu-non-eu-agriculture"],
     "see_also": ["2018/848"]},
]

# ---------------------------------------------------------------------------
# Country clusters (EU_National_Quality_Term)
# ---------------------------------------------------------------------------

# The Union's names for PDO, PGI and TSG in each official language, with the
# abbreviations used beside them (Term Harvester's list, from the language
# versions of the Union symbols; check against the regulations).  They go in
# each country's cluster and as locale extensions of EU_Food_Quality_Scheme.
LANG_SCHEME_NAMES = {
    "bg": {"PDO": ("защитено наименование за произход", "ЗНП"),
           "PGI": ("защитено географско указание", "ЗГУ"),
           "TSG": ("храна с традиционно специфичен характер", "ХТСХ")},
    "cs": {"PDO": ("chráněné označení původu", "CHOP"),
           "PGI": ("chráněné zeměpisné označení", "CHZO"),
           "TSG": ("zaručená tradiční specialita", "ZTS")},
    "da": {"PDO": ("beskyttet oprindelsesbetegnelse", "BOB"),
           "PGI": ("beskyttet geografisk betegnelse", "BGB"),
           "TSG": ("garanteret traditionel specialitet", "GTS")},
    "de": {"PDO": ("geschützte Ursprungsbezeichnung", "g.U."),
           "PGI": ("geschützte geografische Angabe", "g.g.A."),
           "TSG": ("garantiert traditionelle Spezialität", "g.t.S.")},
    "el": {"PDO": ("προστατευόμενη ονομασία προέλευσης", "ΠΟΠ"),
           "PGI": ("προστατευόμενη γεωγραφική ένδειξη", "ΠΓΕ"),
           "TSG": ("εγγυημένο παραδοσιακό ιδιότυπο προϊόν", "ΕΠΙΠ")},
    "es": {"PDO": ("denominación de origen protegida", "DOP"),
           "PGI": ("indicación geográfica protegida", "IGP"),
           "TSG": ("especialidad tradicional garantizada", "ETG")},
    "et": {"PDO": ("kaitstud päritolunimetus", "KPN"),
           "PGI": ("kaitstud geograafiline tähis", "KGT"),
           "TSG": ("garanteeritud traditsiooniline eritunnus", "GTE")},
    "fi": {"PDO": ("suojattu alkuperänimitys", "SAN"),
           "PGI": ("suojattu maantieteellinen merkintä", "SMM"),
           "TSG": ("aito perinteinen tuote", "APT")},
    "fr": {"PDO": ("appellation d'origine protégée", "AOP"),
           "PGI": ("indication géographique protégée", "IGP"),
           "TSG": ("spécialité traditionnelle garantie", "STG")},
    "ga": {"PDO": ("ainm tionscnaimh faoi chosaint", "ATC"),
           "PGI": ("tásc geografach faoi chosaint", "TGC"),
           "TSG": ("speisialtacht thraidisiúnta ráthaithe", "STR")},
    "hr": {"PDO": ("zaštićena oznaka izvornosti", "ZOI"),
           "PGI": ("zaštićena oznaka zemljopisnog podrijetla", "ZOZP"),
           "TSG": ("zajamčeno tradicionalni specijalitet", "ZTS")},
    "hu": {"PDO": ("oltalom alatt álló eredetmegjelölés", "OEM"),
           "PGI": ("oltalom alatt álló földrajzi jelzés", "OFJ"),
           "TSG": ("hagyományos különleges termék", "HKT")},
    "it": {"PDO": ("denominazione d'origine protetta", "DOP"),
           "PGI": ("indicazione geografica protetta", "IGP"),
           "TSG": ("specialità tradizionale garantita", "STG")},
    "lt": {"PDO": ("saugoma kilmės vietos nuoroda", "SKVN"),
           "PGI": ("saugoma geografinė nuoroda", "SGN"),
           "TSG": ("garantuotas tradicinis gaminys", "GTG")},
    "lv": {"PDO": ("aizsargāts cilmes vietas nosaukums", "ACVN"),
           "PGI": ("aizsargāta ģeogrāfiskās izcelsmes norāde", "AĢIN"),
           "TSG": ("garantēta tradicionāla īpatnība", "GTĪ")},
    "mt": {"PDO": ("denominazzjoni protetta tal-oriġini", "DPO"),
           "PGI": ("indikazzjoni ġeografika protetta", "IĠP"),
           "TSG": ("speċjalità tradizzjonali garantita", "STG")},
    "nl": {"PDO": ("beschermde oorsprongsbenaming", "BOB"),
           "PGI": ("beschermde geografische aanduiding", "BGA"),
           "TSG": ("gegarandeerde traditionele specialiteit", "GTS")},
    "pl": {"PDO": ("chroniona nazwa pochodzenia", "ChNP"),
           "PGI": ("chronione oznaczenie geograficzne", "ChOG"),
           "TSG": ("gwarantowana tradycyjna specjalność", "GTS")},
    "pt": {"PDO": ("denominação de origem protegida", "DOP"),
           "PGI": ("indicação geográfica protegida", "IGP"),
           "TSG": ("especialidade tradicional garantida", "ETG")},
    "ro": {"PDO": ("denumire de origine protejată", "DOP"),
           "PGI": ("indicație geografică protejată", "IGP"),
           "TSG": ("specialitate tradițională garantată", "STG")},
    "sk": {"PDO": ("chránené označenie pôvodu", "CHOP"),
           "PGI": ("chránené zemepisné označenie", "CHZO"),
           "TSG": ("zaručená tradičná špecialita", "ZTŠ")},
    "sl": {"PDO": ("zaščitena označba porekla", "ZOP"),
           "PGI": ("zaščitena geografska označba", "ZGO"),
           "TSG": ("zajamčena tradicionalna posebnost", "ZTP")},
    "sv": {"PDO": ("skyddad ursprungsbeteckning", "SUB"),
           "PGI": ("skyddad geografisk beteckning", "SGB"),
           "TSG": ("garanterad traditionell specialitet", "GTS")},
}

# "Mountain product" in the languages Term Harvester has it in.
LANG_MOUNTAIN = {"de": "Bergerzeugnis", "es": "producto de montaña",
                 "fr": "produit de montagne", "it": "prodotto di montagna",
                 "pt": "produto de montanha"}

# Member states, their official EU languages (English left out: its names
# are the Union's own) and, for the cluster title, their English name.
MEMBER_STATES = {
    "AT": ["de"], "BE": ["fr", "nl", "de"], "BG": ["bg"], "CY": ["el"],
    "CZ": ["cs"], "DE": ["de"], "DK": ["da"], "EE": ["et"], "ES": ["es"],
    "FI": ["fi", "sv"], "FR": ["fr"], "GR": ["el"], "HR": ["hr"],
    "HU": ["hu"], "IE": ["ga"], "IT": ["it"], "LT": ["lt"], "LU": ["fr", "de"],
    "LV": ["lv"], "MT": ["mt"], "NL": ["nl"], "PL": ["pl"], "PT": ["pt"],
    "RO": ["ro"], "SE": ["sv"], "SI": ["sl"], "SK": ["sk"],
}

# Each country's own designations: wine traditional terms for PDO or PGI
# wines (Regulation (EU) No 1308/2013, Articles 112-113), complementary
# traditional terms, and national labels.  scheme: the EU scheme the term
# belongs to (broad_mappings), kind: an annotation (national_term_kind),
# parent: another key of the same country.  Descriptions are Term
# Harvester's summaries; check against the national rules.
NATIONAL_TERMS = {
    "FR": [
        {"key": "AOC", "title": "Appellation d'origine contrôlée",
         "aliases": ["AOC", "controlled designation of origin"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": (
             "France's national designation of origin (INAO) for wines, "
             "spirit drinks and dairy and other foods from a defined area "
             "under a specification. For wine it is a traditional term for "
             "a PDO; for other foods the AOC is the national step before "
             "registration as an AOP.")},
        {"key": "grand_cru", "title": "Grand cru",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for some French PDO "
                         "wines, for the best-ranked vineyards of an "
                         "appellation.")},
        {"key": "premier_cru", "title": "Premier cru",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for some French PDO "
                         "wines, for vineyards ranked below grand cru.")},
        {"key": "vin_de_pays", "title": "Vin de pays",
         "aliases": ["country wine"],
         "scheme": "PGI", "kind": "wine_traditional_term",
         "description": ("Traditional term that French PGI wines may carry "
                         "in place of, or beside, IGP.")},
        {"key": "VDQS", "title": "Vin délimité de qualité supérieure",
         "aliases": ["VDQS"], "scheme": "PDO", "status": "obsolete",
         "kind": "wine_traditional_term",
         "description": ("Former French category of wines below AOC, ended "
                         "in 2011; its wines became AOC or IGP.")},
        {"key": "label_rouge", "title": "Label Rouge",
         "aliases": ["red label"], "kind": "national_label",
         "description": (
             "French national quality label for foods and non-food "
             "agricultural products of a higher quality than comparable "
             "products, under a specification approved by INAO; it has no "
             "link to origin and may be combined with an IGP.")},
        {"key": "AB", "title": "Agriculture biologique",
         "aliases": ["AB", "logo AB"], "kind": "national_organic_logo",
         "close": ["eu_quality_scheme:eu_organic_logo"],
         "description": ("France's national organic logo, used beside the EU "
                         "organic logo on products meeting the EU organic "
                         "rules.")},
    ],
    "IT": [
        {"key": "DOCG",
         "title": "Denominazione di origine controllata e garantita",
         "aliases": ["DOCG"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Italy's highest wine designation, a traditional "
                         "term for PDO wines with stricter rules and "
                         "tasting than DOC.")},
        {"key": "DOC", "title": "Denominazione di origine controllata",
         "aliases": ["DOC"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Italian traditional term for PDO wines from a "
                         "defined area under a production specification.")},
        {"key": "IGT", "title": "Indicazione geografica tipica",
         "aliases": ["IGT"], "scheme": "PGI", "kind": "wine_traditional_term",
         "description": ("Italian traditional term for PGI wines.")},
        {"key": "classico", "title": "Classico", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Italian PDO "
                         "wines from the original, oldest zone of an "
                         "appellation.")},
        {"key": "riserva", "title": "Riserva", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Italian PDO "
                         "wines aged for longer than the appellation's "
                         "minimum.")},
        {"key": "superiore", "title": "Superiore", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Italian PDO "
                         "wines with a higher minimum alcohol or lower "
                         "yield than the appellation's basic wine.")},
        {"key": "PAT", "title": "Prodotto agroalimentare tradizionale",
         "aliases": ["PAT", "traditional agri-food product"],
         "kind": "national_list",
         "description": (
             "Italy's national list of traditional agri-food products, kept "
             "by the agriculture ministry with the regions: products made by "
             "methods in consistent use for at least 25 years. It gives no "
             "EU protection to the name.")},
    ],
    "ES": [
        {"key": "DOCa", "title": "Denominación de origen calificada",
         "aliases": ["DOCa", "DOQ", "Denominació d'origen qualificada"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Spain's highest wine designation of origin "
                         "(Rioja, Priorat), a traditional term for PDO "
                         "wines.")},
        {"key": "DO", "title": "Denominación de origen",
         "aliases": ["DO"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Spanish traditional term for PDO wines from a "
                         "defined area under a regulatory council.")},
        {"key": "vino_de_pago", "title": "Vino de pago",
         "aliases": ["VP", "DO Pago"], "scheme": "PDO",
         "kind": "wine_traditional_term",
         "description": ("Spanish traditional term for PDO wines from a "
                         "single estate with its own characteristics.")},
        {"key": "vino_de_calidad", "title":
         "Vino de calidad con indicación geográfica",
         "aliases": ["VC"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Spanish traditional term for PDO wines of an area "
                         "on the way to full DO status.")},
        {"key": "vino_de_la_tierra", "title": "Vino de la tierra",
         "aliases": ["VT"], "scheme": "PGI", "kind": "wine_traditional_term",
         "description": "Spanish traditional term for PGI wines."},
        {"key": "crianza", "title": "Crianza", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Spanish PDO "
                         "wines aged for a set minimum time, partly in "
                         "oak.")},
        {"key": "reserva", "title": "Reserva", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Spanish PDO "
                         "wines aged longer than crianza.")},
        {"key": "gran_reserva", "title": "Gran reserva", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": ("Complementary traditional term for Spanish PDO "
                         "wines aged longest, longer than reserva.")},
    ],
    "DE": [
        {"key": "Pradikatswein", "title": "Prädikatswein",
         "aliases": ["Qualitätswein mit Prädikat", "QmP"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("German traditional term for PDO wines of a set "
                         "ripeness at harvest, without chaptalisation, "
                         "carrying one of the Prädikate.")},
        {"key": "Kabinett", "title": "Kabinett", "parent": "Pradikatswein",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from grapes of the lowest "
                        "Prädikat ripeness."},
        {"key": "Spatlese", "title": "Spätlese", "parent": "Pradikatswein",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from late-harvested ripe grapes."},
        {"key": "Auslese", "title": "Auslese", "parent": "Pradikatswein",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from selected very ripe bunches."},
        {"key": "Beerenauslese", "title": "Beerenauslese",
         "parent": "Pradikatswein", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from selected overripe berries."},
        {"key": "Trockenbeerenauslese", "title": "Trockenbeerenauslese",
         "aliases": ["TBA"], "parent": "Pradikatswein", "scheme": "PDO",
         "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from selected berries shrivelled "
                        "by noble rot."},
        {"key": "Eiswein", "title": "Eiswein", "parent": "Pradikatswein",
         "scheme": "PDO", "kind": "complementary_traditional_term",
         "description": "Prädikat for wines from grapes harvested and "
                        "pressed while frozen."},
        {"key": "Qualitatswein", "title": "Qualitätswein",
         "aliases": ["Qualitätswein bestimmter Anbaugebiete", "QbA"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("German traditional term for PDO wines from one of "
                         "the specified wine-growing regions.")},
        {"key": "Landwein", "title": "Landwein", "scheme": "PGI",
         "kind": "wine_traditional_term",
         "description": "German traditional term for PGI wines."},
    ],
    "AT": [
        {"key": "DAC", "title": "Districtus Austriae Controllatus",
         "aliases": ["DAC"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Austrian traditional term for PDO wines typical of "
                         "a defined wine-growing area.")},
        {"key": "Qualitatswein", "title": "Qualitätswein", "scheme": "PDO",
         "kind": "wine_traditional_term",
         "description": "Austrian traditional term for PDO wines."},
        {"key": "Pradikatswein", "title": "Prädikatswein", "scheme": "PDO",
         "kind": "wine_traditional_term",
         "description": ("Austrian traditional term for PDO wines of a set "
                         "ripeness at harvest, carrying a Prädikat.")},
        {"key": "Landwein", "title": "Landwein", "scheme": "PGI",
         "kind": "wine_traditional_term",
         "description": "Austrian traditional term for PGI wines."},
    ],
    "PT": [
        {"key": "DOC", "title": "Denominação de origem controlada",
         "aliases": ["DOC"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": "Portuguese traditional term for PDO wines."},
        {"key": "IPR", "title": "Indicação de proveniência regulamentada",
         "aliases": ["IPR"], "scheme": "PDO", "kind": "wine_traditional_term",
         "description": ("Portuguese traditional term for PDO wines of an "
                         "area on the way to DOC status.")},
        {"key": "vinho_regional", "title": "Vinho regional",
         "scheme": "PGI", "kind": "wine_traditional_term",
         "description": "Portuguese traditional term for PGI wines."},
    ],
    "GR": [
        {"key": "OPAP", "title": "Ονομασία Προέλευσης Ανωτέρας Ποιότητας",
         "aliases": ["ΟΠΑΠ", "OPAP",
                     "appellation of origin of superior quality"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": "Greek traditional term for PDO dry wines."},
        {"key": "OPE", "title": "Ονομασία Προέλευσης Ελεγχόμενη",
         "aliases": ["ΟΠΕ", "OPE", "controlled appellation of origin"],
         "scheme": "PDO", "kind": "wine_traditional_term",
         "description": "Greek traditional term for PDO sweet wines."},
        {"key": "topikos_oinos", "title": "Τοπικός Οίνος",
         "aliases": ["Topikos Oinos", "regional wine"],
         "scheme": "PGI", "kind": "wine_traditional_term",
         "description": "Greek traditional term for PGI wines."},
    ],
}

# Register giType -> scheme key.
GI_TYPE_SCHEME = {"PDO": "PDO", "PGI": "PGI", "GI": "GI", "TSG": "TSG"}

PRODUCT_TYPES = ["Food", "Wine", "Spirit drink", "Aromatised wine"]

# Combined Nomenclature chapter titles (the Harmonized System's), for the
# food groups when the register gives no product category.
CN_CHAPTERS = {
    "01": "Live animals",
    "02": "Meat and edible meat offal",
    "03": "Fish and crustaceans, molluscs and other aquatic invertebrates",
    "04": ("Dairy produce; birds' eggs; natural honey; edible products of "
           "animal origin, not elsewhere specified or included"),
    "05": "Products of animal origin, not elsewhere specified or included",
    "06": ("Live trees and other plants; bulbs, roots and the like; cut "
           "flowers and ornamental foliage"),
    "07": "Edible vegetables and certain roots and tubers",
    "08": "Edible fruit and nuts; peel of citrus fruit or melons",
    "09": "Coffee, tea, maté and spices",
    "10": "Cereals",
    "11": "Products of the milling industry; malt; starches; inulin; wheat gluten",
    "12": ("Oil seeds and oleaginous fruits; miscellaneous grains, seeds and "
           "fruit; industrial or medicinal plants; straw and fodder"),
    "13": "Lac; gums, resins and other vegetable saps and extracts",
    "14": ("Vegetable plaiting materials; vegetable products not elsewhere "
           "specified or included"),
    "15": ("Animal, vegetable or microbial fats and oils and their cleavage "
           "products; prepared edible fats; animal or vegetable waxes"),
    "16": ("Preparations of meat, of fish, of crustaceans, molluscs or other "
           "aquatic invertebrates, or of insects"),
    "17": "Sugars and sugar confectionery",
    "18": "Cocoa and cocoa preparations",
    "19": "Preparations of cereals, flour, starch or milk; pastrycooks' products",
    "20": "Preparations of vegetables, fruit, nuts or other parts of plants",
    "21": "Miscellaneous edible preparations",
    "22": "Beverages, spirits and vinegar",
    "23": "Residues and waste from the food industries; prepared animal fodder",
    "24": "Tobacco and manufactured tobacco substitutes",
    "33": ("Essential oils and resinoids; perfumery, cosmetic or toilet "
           "preparations"),
    "35": "Albuminoidal substances; modified starches; glues; enzymes",
    "41": "Raw hides and skins (other than furskins) and leather",
    "45": "Cork and articles of cork",
    "51": "Wool, fine or coarse animal hair; horsehair yarn and woven fabric",
    "52": "Cotton",
    "53": "Other vegetable textile fibres; paper yarn and woven fabrics of paper yarn",
}

# English country names for the wine and drink groups (others show the code).
COUNTRY_NAMES = {
    "AD": "Andorra", "AL": "Albania", "AM": "Armenia", "AR": "Argentina",
    "AT": "Austria", "AU": "Australia", "BA": "Bosnia and Herzegovina",
    "BE": "Belgium", "BG": "Bulgaria", "BR": "Brazil", "CA": "Canada",
    "CH": "Switzerland", "CL": "Chile", "CN": "China", "CO": "Colombia",
    "CR": "Costa Rica", "CU": "Cuba", "CY": "Cyprus", "CZ": "Czechia",
    "DE": "Germany", "DK": "Denmark", "DO": "Dominican Republic",
    "EC": "Ecuador", "EE": "Estonia", "ES": "Spain", "FI": "Finland",
    "FR": "France", "GB": "United Kingdom", "GE": "Georgia", "GR": "Greece",
    "GT": "Guatemala", "HR": "Croatia", "HU": "Hungary", "ID": "Indonesia",
    "IE": "Ireland", "IN": "India", "IS": "Iceland", "IT": "Italy",
    "JM": "Jamaica", "JP": "Japan", "KE": "Kenya", "KH": "Cambodia",
    "KR": "Republic of Korea", "LI": "Liechtenstein", "LK": "Sri Lanka",
    "LT": "Lithuania", "LU": "Luxembourg", "LV": "Latvia", "MA": "Morocco",
    "MD": "Moldova", "ME": "Montenegro", "MK": "North Macedonia",
    "MT": "Malta", "MX": "Mexico", "MY": "Malaysia", "NL": "Netherlands",
    "NO": "Norway", "NZ": "New Zealand", "PE": "Peru", "PH": "Philippines",
    "PL": "Poland", "PT": "Portugal", "RO": "Romania", "RS": "Serbia",
    "SE": "Sweden", "SG": "Singapore", "SI": "Slovenia", "SK": "Slovakia",
    "TH": "Thailand", "TN": "Tunisia", "TR": "Türkiye", "UA": "Ukraine",
    "US": "United States", "UY": "Uruguay", "VN": "Viet Nam",
    "ZA": "South Africa", "BO": "Bolivia", "BY": "Belarus",
    "CM": "Cameroon", "GY": "Guyana", "MN": "Mongolia", "NE": "Niger",
    "PK": "Pakistan", "RU": "Russian Federation",
    "ST": "Sao Tome and Principe", "TT": "Trinidad and Tobago",
    "VE": "Venezuela", "GB-NIR": "United Kingdom (Northern Ireland)",
}

# EU usage (EL, UK) -> ISO 3166-1 alpha-2.
_COUNTRY_CODE_FIX = {"EL": "GR", "UK": "GB", "UK(NI)": "GB-NIR"}

_REGISTERED = "REGISTERED"
_PENDING = {"APPLIED", "PUBLISHED"}
_DROPPED = {"REJECTED", "WITHDRAWN"}
_ENDED = {"CANCELLED", "CANCELED", "REMOVED", "EXPIRED"}


# ---------------------------------------------------------------------------
# Reading eAmbrosia records
# ---------------------------------------------------------------------------

def _iso_date(value):
    """An ISO date from eAmbrosia's "21-10-2011", "2011-10-21" or a
    timestamp; None otherwise."""
    if not value or not isinstance(value, str):
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", value)
    if m:
        return "-".join(m.groups())
    m = re.match(r"^(\d{2})[-/.](\d{2})[-/.](\d{4})", value)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return None


def _texts(value, keys=("value", "name", "text", "label")):
    """Strings from a string, a list of strings or a list of dicts."""
    if value is None:
        return []
    if isinstance(value, (str, int, float)):
        value = [value]
    out = []
    for v in value:
        if isinstance(v, dict):
            v = next((v[k] for k in keys if v.get(k)), None)
        if v is None:
            continue
        v = re.sub(r"\s+", " ", str(v)).strip()
        if v and v not in out:
            out.append(v)
    return out


def _product_type(value):
    """Register product type as one of PRODUCT_TYPES (or its own words)."""
    v = re.sub(r"[_\s]+", " ", str(value or "")).strip().lower()
    if not v:
        return "Food"
    if "aromati" in v:
        return "Aromatised wine"
    if "spirit" in v:
        return "Spirit drink"
    if "wine" in v:
        return "Wine"
    if v in ("food", "foodstuff", "foodstuffs", "agricultural",
             "agricultural product", "agricultural products",
             "agricultural products and foodstuffs"):
        return "Food"
    return v[:1].upper() + v[1:]


def _cn(value):
    """[(code, text)] from cnClassification (dicts or strings)."""
    out = []
    for c in value or []:
        code = text = None
        if isinstance(c, dict):
            code = next((str(c[k]) for k in ("cnCode", "code", "cn", "value")
                         if c.get(k)), None)
            text = next((c[k] for k in ("cnText", "cnTranslation", "text",
                                        "description") if c.get(k)), None)
        else:
            code = str(c)
        if code:
            code = re.sub(r"\s+", "", code)
        if text:
            text = re.sub(r"\s+", " ", str(text)).strip()
            if not code:     # "220400000080" or "0406 Cheese and curd"
                m = re.match(r"^([\d ]*\d)(?:\s+(\D.*))?$", text)
                if m:
                    code = m.group(1).replace(" ", "")
                    text = m.group(2)
        if code or text:
            out.append((code, text))
    return out


def normalize_record(rec):
    """One eAmbrosia (v1 or v2) or GIview record as a flat dict; None when it
    has no giIdentifier."""
    if not isinstance(rec, dict):
        return None
    if isinstance(rec.get("basicData"), dict):          # EUIPO GIview
        rec = dict(rec["basicData"], giIdentifier=rec.get("giIdentifier")
                   or rec.get("id"))
    gid = str(rec.get("giIdentifier") or "").strip()
    if not gid:
        return None
    reg = rec.get("registration") if isinstance(rec.get("registration"), dict) else {}
    file_number = (reg.get("fileNumber") or rec.get("fileNumber") or "").strip()
    # The file number's prefix is the register's current scheme: the older
    # API still says GI for spirit drinks that the current API, and their
    # file numbers (PGI-FR-01870), give as PGI.
    gi_type = str(rec.get("giType") or "").strip().upper()
    prefix = file_number.split("-")[0].upper() if file_number else ""
    if prefix in ("PDO", "PGI", "TSG") and gi_type in ("", "GI", prefix):
        gi_type = prefix
    status = str(reg.get("status") or rec.get("status") or "").strip().upper()
    removed = bool(rec.get("removedFlag")) or bool(reg.get("cancellationDate"))
    legal = rec.get("legalInstrument")
    legal = legal[0] if isinstance(legal, list) and legal else legal
    legal = legal if isinstance(legal, dict) else {}
    countries = [_COUNTRY_CODE_FIX.get(c.upper(), c.upper())
                 for c in _texts(rec.get("countries"),
                                 keys=("code", "value", "name"))]
    return {
        "id": gid,
        "names": _texts(rec.get("protectedNames")),
        "transcriptions": _texts(rec.get("transcriptions")),
        "file_number": file_number,
        "gi_type": gi_type,
        "product_type": _product_type(rec.get("productType")),
        "countries": countries,
        "third_country": bool(rec.get("thirdCountry")
                              or rec.get("thirdCountryFlag")),
        "status": status or _REGISTERED,
        "removed": removed,
        "registration_date": _iso_date(reg.get("registrationDate")
                                       or rec.get("euProtectionDate")
                                       or rec.get("registrationDate")),
        "modified": str(rec.get("modificationDateTime")
                        or rec.get("modificationDate") or ""),
        "cn": _cn(rec.get("cnClassification")),
        "category_ids": [c for c in _texts(rec.get("productCategories"),
                                           keys=("id", "code", "value"))
                         if re.fullmatch(r"[\d.]+", c)],
        "categories": [c for c in _texts(rec.get("productCategories"),
                                         keys=("text", "name", "description",
                                               "label", "value"))
                       if not re.fullmatch(r"[\d.]+", c)],
        "legal_uri": legal.get("uri") or legal.get("url"),
    }


def records_from_json(data):
    """Raw records from an API answer or saved file: a list, a page
    ({"content": [...]}) or GIview's {"resultRecords": [...]}."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("content", "resultRecords", "records", "items", "data"):
            if isinstance(data.get(k), list):
                return data[k]
        if data.get("giIdentifier"):
            return [data]
    return []


def read_records(blobs):
    """{giIdentifier: normalized record} from JSON texts, merged; the most
    recently modified copy of a record wins, and fields it lacks are taken
    from the other copies."""
    merged = {}
    for text in blobs:
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            continue
        for raw in records_from_json(data):
            r = normalize_record(raw)
            if not r:
                continue
            old = merged.get(r["id"])
            if old is None:
                merged[r["id"]] = r
                continue
            new, other = (r, old) if r["modified"] >= old["modified"] else (old, r)
            for k, v in other.items():
                if not new.get(k) and v:
                    new[k] = v
            merged[r["id"]] = new
    return merged


def _read_zip(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        return [zf.read(n).decode("utf-8") for n in sorted(zf.namelist())
                if n.lower().endswith(".json")]


def _add_to_zip(zip_path, member, text):
    """Add or replace one member of the zip."""
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    kept = {}
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as zf:
            kept = {n: zf.read(n) for n in zf.namelist() if n != member}
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for n, b in kept.items():
            zf.writestr(n, b)
        zf.writestr(member, text)


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def _get_json(url):
    headers = dict(BROWSER_HEADERS)
    headers["Accept"] = "application/json"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def download_register(zip_path, tsg_ids=None):
    """Download the register from eAmbrosia's API (v2 pages, then v1, then
    one record per tsg_ids entry, since the list endpoints leave TSGs out)
    into zip_path; True when at least one answered."""
    got = False
    if tsg_ids:
        records = []
        for gid in tsg_ids:
            try:
                records += records_from_json(_get_json(API_DETAIL + str(gid)))
            except Exception as e:
                print(f"  Error fetching {API_DETAIL}{gid}: {e}",
                      file=sys.stderr)
        if records:
            _add_to_zip(zip_path, "eambrosia_tsg.json",
                        json.dumps(records, ensure_ascii=False))
            print(f"  {len(records)} records by identifier (tsg_ids)")
            got = True
    try:
        records, page, pages = [], 0, 1
        while page < pages:
            url = f"{API_V2}?size={PAGE_SIZE}&page={page}"
            print(f"  Fetching {url} ...")
            data = _get_json(url)
            records += records_from_json(data)
            pages = int(data.get("totalPages") or 1) if isinstance(data, dict) else 1
            page += 1
        if records:
            _add_to_zip(zip_path, "eambrosia_v2.json",
                        json.dumps(records, ensure_ascii=False))
            print(f"  {len(records)} records (v2)")
            got = True
    except Exception as e:
        print(f"  Error fetching {API_V2}: {e}", file=sys.stderr)
    try:
        print(f"  Fetching {API_V1} ...")
        records = records_from_json(_get_json(API_V1))
        if records:
            _add_to_zip(zip_path, "eambrosia_v1.json",
                        json.dumps(records, ensure_ascii=False))
            print(f"  {len(records)} records (v1)")
            got = True
    except Exception as e:
        print(f"  Error fetching {API_V1}: {e}", file=sys.stderr)
    if not got:
        print("  Open these addresses in a browser, save each answer as a "
              ".json file, and run -a with the saved files' paths:\n"
              f"    {API_V2}?size={PAGE_SIZE}&page=0 (and page=1, ...)\n"
              f"    {API_V1}",
              file=sys.stderr)
    return got


# ---------------------------------------------------------------------------
# Build (-c)
# ---------------------------------------------------------------------------

def _law(refs):
    return [LAW[r] for r in refs if r in LAW]


def build_scheme_enum():
    pvs = {}
    for s in SCHEMES:
        pv = {"title": s["title"]}
        if s.get("description"):
            pv["description"] = s["description"]
        if s.get("parent"):
            pv["is_a"] = f"eu_quality_scheme:{s['parent']}"
        if s.get("aliases"):
            pv["aliases"] = list(s["aliases"])
        if s.get("exact"):
            pv["exact_mappings"] = list(s["exact"])
        if s.get("close"):
            pv["close_mappings"] = list(s["close"])
        if s.get("see_also"):
            pv["see_also"] = _law(s["see_also"])
        if s.get("annotations"):
            pv["annotations"] = dict(s["annotations"])
        pvs[f"eu_quality_scheme:{s['key']}"] = pv
    return pvs


def build_national_enum():
    """EU_National_Quality_Term: a cluster per member state holding its
    languages' names for the EU schemes (exact_mappings to them) and its own
    designations (broad_mappings to the EU scheme they belong to)."""
    pvs = {}
    for cc in sorted(MEMBER_STATES, key=lambda c: COUNTRY_NAMES[c]):
        country = COUNTRY_NAMES[cc]
        pvs[country] = {"title": country, "annotations": {"country": cc}}
        langs = MEMBER_STATES[cc]
        for lang in langs:
            for scheme in ("PDO", "PGI", "TSG"):
                name, abbr = LANG_SCHEME_NAMES[lang][scheme]
                pvs[f"eu_national_term:{cc}_{lang}_{scheme}"] = {
                    "title": name, "is_a": country, "aliases": [abbr],
                    "exact_mappings": [f"eu_quality_scheme:{scheme}"],
                    "annotations": {"country": cc, "language": lang,
                                    "national_term_kind": "eu_scheme_name"}}
            if lang in LANG_MOUNTAIN:
                pvs[f"eu_national_term:{cc}_{lang}_mountain_product"] = {
                    "title": LANG_MOUNTAIN[lang], "is_a": country,
                    "exact_mappings": ["eu_quality_scheme:mountain_product"],
                    "annotations": {"country": cc, "language": lang,
                                    "national_term_kind": "eu_scheme_name"}}
        for t in NATIONAL_TERMS.get(cc, []):
            pv = {"title": t["title"],
                  "is_a": (f"eu_national_term:{cc}_{t['parent']}"
                           if t.get("parent") else country)}
            if t.get("description"):
                pv["description"] = t["description"]
            if t.get("aliases"):
                pv["aliases"] = list(t["aliases"])
            if t.get("status"):
                pv["status"] = t["status"]
            if t.get("scheme"):
                pv["broad_mappings"] = [f"eu_quality_scheme:{t['scheme']}"]
            if t.get("close"):
                pv["close_mappings"] = list(t["close"])
            pv["annotations"] = {"country": cc, "language": langs[0],
                                 "national_term_kind": t["kind"]}
            pvs[f"eu_national_term:{cc}_{t['key']}"] = pv
    return pvs


def scheme_locales(langs, key, source_id, version):
    """extensions.locales: each language's names for PDO, PGI, TSG (and
    mountain product) as titles of EU_Food_Quality_Scheme values."""
    value = {}
    for lang in langs or []:
        if lang == "en" or lang not in LANG_SCHEME_NAMES:
            continue
        lp = {}
        for scheme, (name, abbr) in LANG_SCHEME_NAMES[lang].items():
            lp[f"eu_quality_scheme:{scheme}"] = {"title": name,
                                                 "aliases": [abbr]}
        if lang in LANG_MOUNTAIN:
            lp["eu_quality_scheme:mountain_product"] = {
                "title": LANG_MOUNTAIN[lang]}
        value[lang] = {"id": source_id, "name": key, "version": version,
                       "in_language": lang,
                       "enums": {SCHEME_ENUM: {"permissible_values": lp}}}
    return {"locales": {"tag": "locales", "value": value}} if value else {}


def _country_group(r):
    """(country key, country title, annotations, subgroup key, subgroup
    title) for group_by: country."""
    pt = r["product_type"]
    if len(r["countries"]) == 1:
        cc = r["countries"][0]
        c = COUNTRY_NAMES.get(cc, cc)
        return c, c, {"country": cc}, f"{c} - {pt}", f"{pt} from {c}"
    c = "Several countries" if r["countries"] else "Country not given"
    return c, c, {}, f"{c} - {pt}", f"{pt}: {c.lower()}"


def _group(r):
    """(key, title, annotations) of a register value's group under its
    product type."""
    pt = r["product_type"]
    if pt in ("Food",) or r["gi_type"] == "TSG" or pt not in PRODUCT_TYPES:
        if r["categories"]:
            c = r["categories"][0]
            return f"{pt} - {c}", c, {"eu_product_category": c}
        chapter = next((code[:2] for code, _ in r["cn"]
                        if code and code[:2].isdigit()), None)
        if chapter:
            return (f"{pt} - CN {chapter}",
                    CN_CHAPTERS.get(chapter, f"CN chapter {chapter}"),
                    {"cn_chapter": chapter})
        return f"{pt} - other", f"{pt}: other products", {}
    if len(r["countries"]) == 1:
        cc = r["countries"][0]
        return (f"{pt} - {cc}", f"{pt} from {COUNTRY_NAMES.get(cc, cc)}",
                {"country": cc})
    if r["countries"]:
        return (f"{pt} - several countries",
                f"{pt} from several countries", {})
    return f"{pt} - other", f"{pt}: country not given", {}


def _value(r, scheme):
    names = r["names"] or [r["file_number"] or r["id"]]
    pv = {"title": " / ".join(names)}
    aliases = (names if len(names) > 1 else []) + [
        t for t in r["transcriptions"] if t not in names]
    if aliases:
        pv["aliases"] = aliases
    if r["status"] in _ENDED or r["removed"]:
        pv["status"] = "obsolete"
    pv["broad_mappings"] = [f"eu_quality_scheme:{scheme}"]
    if r["legal_uri"]:
        pv["see_also"] = [r["legal_uri"]]
    ann = {}
    if r["file_number"]:
        ann["eambrosia_file_number"] = r["file_number"]
    ann["eu_gi_type"] = r["gi_type"]
    ann["eu_product_type"] = r["product_type"]
    if r["countries"]:
        ann["countries"] = list(r["countries"])
    if r["third_country"]:
        ann["third_country"] = True
    if r["registration_date"]:
        ann["registration_date"] = r["registration_date"]
    codes = [c for c, _ in r["cn"] if c]
    if codes:
        ann["cn_codes"] = codes
    if r["categories"]:
        ann["eu_product_category"] = r["categories"][0]
    if r.get("category_ids"):
        ann["eambrosia_product_category_ids"] = list(r["category_ids"])
    if r["status"] != _REGISTERED:
        ann["eambrosia_status"] = r["status"]
    pv["annotations"] = ann
    return pv


def build_register_enums(records, product_types=None, pending=False,
                         groups=True, group_by="country"):
    """({enum name: permissible_values}, counts) from normalized records."""
    keep_types = ({_product_type(p) for p in product_types}
                  if product_types else None)
    by_enum = {"EU_PDO": [], "EU_PGI": [], "EU_TSG": []}
    counts = {"kept": 0, "pending_left_out": 0, "rejected_left_out": 0,
              "type_left_out": 0, "unknown_scheme": 0, "obsolete": 0}
    for r in records.values():
        scheme = GI_TYPE_SCHEME.get(r["gi_type"])
        if not scheme:
            counts["unknown_scheme"] += 1
            continue
        if r["status"] in _DROPPED:
            counts["rejected_left_out"] += 1
            continue
        if r["status"] in _PENDING and not pending:
            counts["pending_left_out"] += 1
            continue
        if keep_types and r["product_type"] not in keep_types:
            counts["type_left_out"] += 1
            continue
        by_enum[REGISTER_ENUMS[r["gi_type"]]].append((r, scheme))
        counts["kept"] += 1
    out = {}
    type_rank = {t: i for i, t in enumerate(PRODUCT_TYPES)}
    for enum, items in by_enum.items():
        pvs = {}
        if not groups:
            for r, scheme in sorted(items, key=lambda x: (
                    " / ".join(x[0]["names"]).casefold(), x[0]["id"])):
                pvs[f"eambrosia:{r['id']}"] = _value(r, scheme)
                counts["obsolete"] += pvs[f"eambrosia:{r['id']}"].get(
                    "status") == "obsolete"
            out[enum] = pvs
            continue
        if group_by == "country":
            ctree = {}
            for r, scheme in items:
                ck, ct, cann, sk, st = _country_group(r)
                node = ctree.setdefault(ck, [ct, cann, {}])
                node[2].setdefault(sk, [st, r["product_type"], []])[2].append(
                    (r, scheme))
            last = {"Several countries": 1, "Country not given": 2}
            for ck in sorted(ctree, key=lambda c: (last.get(c, 0), c)):
                ct, cann, subs = ctree[ck]
                pvs[ck] = {"title": ct}
                if cann:
                    pvs[ck]["annotations"] = dict(cann)
                for sk in sorted(subs, key=lambda k: (
                        type_rank.get(subs[k][1], 99), k)):
                    st, pt, members = subs[sk]
                    pvs[sk] = {"title": st, "is_a": ck,
                               "annotations": {"eu_product_type": pt}}
                    for r, scheme in sorted(members, key=lambda x: (
                            " / ".join(x[0]["names"]).casefold(), x[0]["id"])):
                        pv = _value(r, scheme)
                        pv = {"title": pv.pop("title"), "is_a": sk, **pv}
                        pvs[f"eambrosia:{r['id']}"] = pv
                        counts["obsolete"] += pv.get("status") == "obsolete"
            out[enum] = pvs
            continue
        tree = {}
        for r, scheme in items:
            gkey, gtitle, gann = _group(r)
            tree.setdefault(r["product_type"], {}).setdefault(
                gkey, [gtitle, gann, []])[2].append((r, scheme))
        for pt in sorted(tree, key=lambda t: (type_rank.get(t, 99), t)):
            pvs[pt] = {"title": pt, "annotations": {"eu_product_type": pt}}
            for gkey in sorted(tree[pt]):
                gtitle, gann, members = tree[pt][gkey]
                g = {"title": gtitle, "is_a": pt}
                if gann:
                    g["annotations"] = dict(gann)
                pvs[gkey] = g
                for r, scheme in sorted(members, key=lambda x: (
                        " / ".join(x[0]["names"]).casefold(), x[0]["id"])):
                    pv = _value(r, scheme)
                    pv = {"title": pv.pop("title"), "is_a": gkey, **pv}
                    pvs[f"eambrosia:{r['id']}"] = pv
                    counts["obsolete"] += pv.get("status") == "obsolete"
        out[enum] = pvs
    return out, counts


_ENUM_META = {
    SCHEME_ENUM: (
        "EU food quality schemes",
        "The European Union's quality schemes and quality labelling terms "
        "for food, wine and spirit drinks: geographical indications (PDO, "
        "PGI, GI), traditional specialities guaranteed (TSG), optional "
        "quality terms, the outermost regions and organic labelling."),
    NATIONAL_ENUM: (
        "EU quality terms by country",
        "A cluster per EU member state: its official languages' names for "
        "the EU schemes (AOP, DOP, g.U., ...; exact mappings to "
        "EU_Food_Quality_Scheme) and, for France, Italy, Spain, Germany, "
        "Austria, Portugal and Greece, its own designations: wine "
        "traditional terms for PDO and PGI wines (AOC, DOCG, DOCa, "
        "Prädikatswein, ...), complementary traditional terms and national "
        "labels (Label Rouge, PAT), with broad mappings to the EU scheme "
        "they belong to. Descriptions are Term Harvester's summaries."),
    "EU_PDO": (
        "EU protected designations of origin",
        "Names registered as protected designations of origin (PDO) in "
        "eAmbrosia, the Union register of geographical indications, under "
        "their country, then product type (group_by: product puts product "
        "type first)."),
    "EU_PGI": (
        "EU protected geographical indications",
        "Names registered as protected geographical indications (PGI), and "
        "geographical indications (GI) of spirit drinks and aromatised "
        "wines, in eAmbrosia, the Union register of geographical "
        "indications, under their country, then product type."),
    "EU_TSG": (
        "EU traditional specialities guaranteed",
        "Names registered as traditional specialities guaranteed (TSG) in "
        "eAmbrosia, the Union register, under the country that applied, "
        "then product type."),
}


def _locales(source, locales, config_file):
    """Languages for the locale extensions: the entry's own locales:, else the
    ones -c passes, else the config file's top-level locales:."""
    if source.get("locales"):
        return list(source["locales"])
    if locales:
        return list(locales)
    try:
        with open(config_file) as f:
            return list((yaml.safe_load(f) or {}).get("locales") or [])
    except OSError:
        return []


def _newest_date(records):
    dates = [_iso_date(r["modified"]) for r in records.values()]
    dates = [d for d in dates if d]
    return max(dates) if dates else ""


def process_eu_quality_schemes_source(key, source, config_file=MENU_CONFIG,
                                      locales=None):
    """Write sources/{key}.yaml from SCHEMES and the register copies in
    sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    records = {}
    if os.path.exists(zip_path):
        records = read_records(_read_zip(zip_path))
    if not records:
        print(f"  {key}: no eAmbrosia register data in {zip_path}, so only "
              f"{SCHEME_ENUM} is written (run -f {key}, or -a with saved API "
              f"answers)", file=sys.stderr)
    wanted = list(source.get("enums") or ENUM_ORDER)
    register, counts = build_register_enums(
        records, product_types=source.get("product_types"),
        pending=bool(source.get("pending")),
        groups=source.get("groups", True) is not False,
        group_by=source.get("group_by") or "country")
    enums = {}
    for name in ENUM_ORDER:
        if name not in wanted:
            continue
        if name == SCHEME_ENUM:
            pvs = build_scheme_enum()
        elif name == NATIONAL_ENUM:
            pvs = build_national_enum()
        else:
            pvs = register.get(name)
        if not pvs:
            continue
        title, desc = _ENUM_META[name]
        enums[name] = {"title": title, "description": desc + " " + _LICENCE,
                       "see_also": ([REGISTER_PAGE] if name.startswith("EU_P")
                                    or name == "EU_TSG" else [SCHEMES_PAGE]),
                       "permissible_values": pvs}
    if records and not register.get("EU_TSG"):
        print(f"  {key}: the register copies hold no TSG names (eAmbrosia's "
              f"list endpoints leave them out; see tsg_ids:)", file=sys.stderr)
    version = str(source.get("version") or _newest_date(records) or "")
    prefixes = dict(PREFIXES)
    prefixes.update(source.get("prefixes") or {})
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or API_V2,
        name=key,
        title=source.get("title") or "EU food quality schemes",
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license=_LICENCE,
        prefixes=prefixes,
        enums=enums,
    )
    schema["see_also"] = [SCHEMES_PAGE, REGISTER_PAGE, LAW["2024/1143"]]
    if SCHEME_ENUM in enums:
        ext = scheme_locales(_locales(source, locales, config_file), key,
                             schema["id"], version)
        if ext:
            schema["extensions"] = ext
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    total = sum(len(e["permissible_values"]) for e in enums.values())
    log_extraction(key, doc_detail="EU quality schemes + eAmbrosia register",
                   count=total)
    if records:
        print(f"  {counts['kept']} register names kept "
              f"({counts['obsolete']} obsolete); left out: "
              f"{counts['pending_left_out']} applications, "
              f"{counts['rejected_left_out']} rejected, "
              f"{counts['type_left_out']} other product types, "
              f"{counts['unknown_scheme']} of unknown type")
    return schema


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def fetch_eu_quality_schemes_source(key, source, config_file=MENU_CONFIG,
                                    locales=None):
    """Re-download the register into sources/{key}.zip, then rebuild."""
    if download_register(f"sources/{key}.zip", source.get("tsg_ids")):
        update_source_config(
            key, {"download_date": datetime.date.today().isoformat()},
            config_file)
    process_eu_quality_schemes_source(key, source, config_file)


def _saved_register(path):
    """The text of a saved eAmbrosia JSON file, else None."""
    if not (os.path.isfile(path) and path.lower().endswith(".json")):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        data = json.loads(text)
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    recs = records_from_json(data)
    return text if recs and normalize_record(recs[0]) else None


def match_eu_quality_schemes(url, config_file=MENU_CONFIG):
    """Return True if url is a shorthand (EU_FOOD_QUALITY_SCHEMES, EAMBROSIA,
    ...), an eAmbrosia register or API address, or a saved eAmbrosia JSON
    file, and was handled."""
    url = url.strip()
    saved = _saved_register(url)
    is_url = url.startswith(("http://", "https://")) and (
        "eambrosia" in url.lower())
    if url.upper() not in SHORTHANDS and not is_url and saved is None:
        return False
    key = DEFAULT_KEY
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    zip_path = f"sources/{key}.zip"
    if saved is not None:
        _add_to_zip(zip_path, os.path.basename(url), saved)
        print(f"  Stored {url} in {zip_path}")
    elif key in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{key}' already exists in "
              f"{config_file} (-f {key} refreshes it)", file=sys.stderr)
        return True
    elif not download_register(zip_path):
        print(f"  {key}: adding the entry anyway; until the register is "
              f"stored only {SCHEME_ENUM} is written", file=sys.stderr)
    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        entry = make_source_entry(
            key, API_V2, CONTENT_TYPE, "zip",
            title="EU food quality schemes",
            description=_DESCRIPTION)
        entry["see_also"] = [SCHEMES_PAGE, REGISTER_PAGE]
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    process_eu_quality_schemes_source(key, entry, config_file)
    return True
