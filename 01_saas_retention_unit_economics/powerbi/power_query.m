// Power Query M — Import Project 01 clean CSV (update folder path to your local powerbi/data folder)
let
    Source = Csv.Document(File.Contents("C:\Users\Subrat\Downloads\Games\mba-analytics-portfolio\01_saas_retention_unit_economics\powerbi\data\tableau_telco_clean.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"customerID", type text}, {"Contract", type text}, {"PaymentMethod", type text},
        {"InternetService", type text}, {"tenure", Int64.Type}, {"MonthlyCharges", Currency.Type},
        {"TotalCharges", Currency.Type}, {"Churn", type text}, {"ChurnFlag", Int64.Type}
    }),
    TenureBand = Table.AddColumn(Typed, "TenureBand", each
        if [tenure] <= 6 then "1. M0-M6"
        else if [tenure] <= 12 then "2. M7-M12"
        else if [tenure] <= 24 then "3. M13-M24"
        else if [tenure] <= 48 then "4. M25-M48"
        else "5. M49-M72", type text)
in
    TenureBand
