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



def test_extracts_only_public_static_aura_enabled_methods():
    from metascope.apex import extract_aura_enabled_methods

    source = """public with sharing class AccountController {
    @AuraEnabled(cacheable=true)
    public static List<Account> getAccounts(String searchKey) {
        return new List<Account>();
    }

    @AuraEnabled
    private static void privateMethod() {}
    @AuraEnabled
    public void nonStaticMethod() {}
    // @AuraEnabled public static void fakeComment() {}
    String note = '@AuraEnabled public static void fakeString() {}';
}
"""
    methods = extract_aura_enabled_methods(source)
    assert [(method.name, method.line) for method in methods] == [
        ("getAccounts", 3)
    ]



def test_is_apex_test_class_detects_annotation_and_legacy_testmethod():
    from metascope.apex import is_apex_test_class

    assert is_apex_test_class(
        "@IsTest(SeeAllData=false) private class AccountServiceSpec {}"
    )
    assert is_apex_test_class(
        "private class LegacyTests { static testMethod void checks() {} }"
    )


def test_is_apex_test_class_ignores_comments_and_string_literals():
    from metascope.apex import is_apex_test_class

    source = """
// @IsTest
/* @isTest */
private class DocumentationExample {
    String note = '@IsTest';
}
"""
    assert not is_apex_test_class(source)
