// Power Query M — Project 03 Credit Risk
let
    Source = Csv.Document(File.Contents("C:\Users\Subrat\Downloads\Games\mba-analytics-portfolio\03_fintech_credit_risk_portfolio_sim\powerbi\data\tableau_credit_clean.csv"), [Delimiter=",", Encoding=65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"loan_amnt", Currency.Type}, {"loan_int_rate", type number}, {"loan_percent_income", Percentage.Type}, {"loan_status", Int64.Type}})
in
    Typed
