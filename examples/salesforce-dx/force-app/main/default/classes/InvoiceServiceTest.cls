@IsTest
private class InvoiceServiceTest {
    @IsTest
    static void createsDraftInvoice() {
        Test.startTest();
        Invoice__c invoice = InvoiceService.createDraft('Example Customer');
        Test.stopTest();
        System.assertEquals('Draft', invoice.Status__c);
    }
}
