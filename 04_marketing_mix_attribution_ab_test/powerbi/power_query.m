// Power Query M — Project 04 MMM Channel Table
let
    Source = Csv.Document(File.Contents("C:\Users\Subrat\Downloads\Games\mba-analytics-portfolio\04_marketing_mix_attribution_ab_test\powerbi\data\mmm_channel_optimization.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"current_spend_k", type number}, {"optimal_spend_k", type number}, {"marginal_roi_at_curr_x", type number}})
in
    Typed
