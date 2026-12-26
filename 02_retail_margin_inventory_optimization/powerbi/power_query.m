// Power Query M — Project 02 Retail Flat Extract
let
    Source = Csv.Document(File.Contents("C:\Users\Subrat\Downloads\Games\mba-analytics-portfolio\02_retail_margin_inventory_optimization\powerbi\data\tableau_retail_flat.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"Order Date", type date}, {"Sales", Currency.Type}, {"Profit", Currency.Type}, {"Quantity", Int64.Type}, {"Discount", Percentage.Type}})
in
    Typed
