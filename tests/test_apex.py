from metascope.apex import tokenize_apex


def test_tokenizer_ignores_comments_and_quoted_strings():
    source = r"""
// FakeCommentClass and Invoice__c
/* BlockCommentClass
   InvoiceService */
String note = 'InvoiceService and Invoice__c';
// AnotherFakeClass
String escaped = 'It\'s still InvoiceService';
InvoiceService service = new InvoiceService();
List<Invoice__c> rows = [SELECT Status__c FROM Invoice__c];
"""
    tokens = tokenize_apex(source)
    values = [token.value for token in tokens]

    assert "FakeCommentClass" not in values
    assert "BlockCommentClass" not in values
    assert "AnotherFakeClass" not in values
    assert values.count("InvoiceService") == 2
    assert values.count("Invoice__c") == 2
    assert values.count("Status__c") == 1


def test_tokenizer_preserves_line_and_column_locations():
    source = "String value = 'ignored';\n    InvoiceService.run();"
    tokens = tokenize_apex(source)
    token = next(item for item in tokens if item.value == "InvoiceService")

    assert token.line == 2
    assert token.column == 5


def test_tokenizer_handles_unterminated_comment_and_string_safely():
    assert tokenize_apex("/* never closed InvoiceService") == []
    values = [token.value for token in tokenize_apex("String value = 'never closed InvoiceService")]
    assert values == ["String", "value"]
