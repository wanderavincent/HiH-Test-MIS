// =====================================================================
// Harmony in Habitat: Power BI loader (Power Query M)
// Home > Get data > Blank query > Advanced editor. One query per block, named as the heading.
// =====================================================================

// ---------- Query: CsvFolder  (text parameter: the MIS data\csv folder on your laptop)
"D:\Work\Harmony in Habitat\MEL\MIS\data\csv\"

// ---------- Query: fnCsv  (helper function)
(name as text) as table =>
let
    Source   = Csv.Document(File.Contents(CsvFolder & name), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted

// ---------- Query: Indicators
let
    T = fnCsv("indicators.csv"),
    LevelGroup = Table.AddColumn(T, "level_group", each Text.BeforeDelimiter([level], " "), type text)
in
    LevelGroup

// ---------- Query: Periods   (project quarters: Y2-Q2 = Jul-Sep 2026)
let
    T = fnCsv("periods.csv"),
    Typed = Table.TransformColumnTypes(T, {{"start", type date}, {"end", type date}, {"sort", Int64.Type}}, "en-US")
in
    Typed

// ---------- Query: Progress   (indicator x quarter x landscape; status already worked out)
let
    T = fnCsv("progress.csv"),
    Typed = Table.TransformColumnTypes(T, {
        {"value", type number}, {"entries_value", type number}, {"women", type number}, {"men", type number},
        {"youth", type number}, {"ip", type number}, {"sex_coverage", type number}, {"youth_coverage", type number},
        {"baseline", type number}, {"expected", type number}, {"target2026", type number},
        {"milestone_2027", type number}, {"target_2030", type number}, {"pct_of_target", type number},
        {"ratio_to_expected", type number}}, "en-US")
in
    Typed

// ---------- Query: Entries   (every tracker entry: partner, landscape, women/men/youth, MoV, checks)
let
    T = fnCsv("entries.csv"),
    Typed = Table.TransformColumnTypes(T, {{"value", type number}, {"women", type number}, {"men", type number},
        {"youth", type number}, {"ip", type number}}, "en-US")
in
    Typed

// ---------- Query: Reporting   (partner x quarter)
let
    T = fnCsv("reporting.csv"),
    Typed = Table.TransformColumnTypes(T, {{"entries", Int64.Type}, {"indicator_entries", Int64.Type},
        {"with_value", Int64.Type}, {"with_mov", Int64.Type}, {"issues", Int64.Type}})
in
    Typed

// ---------- Query: DataChecks
let
    T = fnCsv("data_checks.csv")
in
    T
