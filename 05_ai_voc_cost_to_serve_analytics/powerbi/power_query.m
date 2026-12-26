// Power Query M — Project 05 VoC ROI Roadmap
let
    Source = Csv.Document(File.Contents("C:\Users\Subrat\Downloads\Games\mba-analytics-portfolio\05_ai_voc_cost_to_serve_analytics\powerbi\data\roi_prioritized_roadmap.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"complaint_volume", Int64.Type}, {"est_total_dollars_at_risk", Currency.Type}, {"est_annualized_savings_usd", Currency.Type}})
in
    Typed
