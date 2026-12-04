// =====================================================================
// Harmony in Habitat: Power BI loader (Power Query M)
// In Power BI Desktop: Home > Get data > Blank query > Advanced editor.
// Create one query per block below, named exactly as the heading.
// =====================================================================

// ---------- Query: BaseUrl  (a text parameter; change it once, every query follows)
// Public demo repo:
"https://raw.githubusercontent.com/wanderavincent/HiH-Test-MIS/main/data/csv/"
// For a OneDrive/SharePoint synced folder use e.g.  "C:\Users\you\OneDrive\HiH\data\csv\"  and swap
// Web.Contents(BaseUrl & "x.csv")  for  File.Contents(BaseUrl & "x.csv")  in the blocks below.

// ---------- Query: Indicators
let
    Source   = Csv.Document(Web.Contents(BaseUrl & "indicators.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                 {"baseline_all", type number}, {"baseline_mau", type number}, {"baseline_tsv", type number},
                 {"milestone2027_all", type number}, {"milestone2027_mau", type number}, {"milestone2027_tsv", type number},
                 {"target2030_all", type number}, {"target2030_mau", type number}, {"target2030_tsv", type number}}, "en-US"),
    LevelGroup = Table.AddColumn(Typed, "level_group", each Text.BeforeDelimiter([level], " "), type text)
in
    LevelGroup

// ---------- Query: Periods
let
    Source   = Csv.Document(Web.Contents(BaseUrl & "periods.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"year", Int64.Type}, {"quarter", Int64.Type}, {"period_start", type date}, {"period_end", type date}}, "en-US"),
    Sort     = Table.AddColumn(Typed, "period_sort", each [year] * 4 + [quarter], Int64.Type)
in
    Sort

// ---------- Query: Progress   (one row per indicator x quarter x landscape x sex/youth; status is already worked out)
let
    Source   = Csv.Document(Web.Contents(BaseUrl & "progress.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                 {"value", type number}, {"baseline", type number}, {"expected", type number},
                 {"milestone_2027", type number}, {"target_2030", type number},
                 {"pct_of_target", type number}, {"ratio_to_expected", type number}}, "en-US"),
    ViewKey  = Table.AddColumn(Typed, "view_key", each [disagg_type] & "|" & [disagg_value], type text)
in
    ViewKey

// ---------- Query: Values   (every submitted number with partner and source; for audit and drill-through)
let
    Source   = Csv.Document(Web.Contents(BaseUrl & "values.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"value", type number}, {"submitted_on", type date}}, "en-US")
in
    Typed

// ---------- Query: Reporting   (partner x quarter return status)
let
    Source   = Csv.Document(Web.Contents(BaseUrl & "reporting_status.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"rows_expected", Int64.Type}, {"rows_reported", Int64.Type}, {"completeness", type number}, {"submitted_on", type date}}, "en-US")
in
    Typed
