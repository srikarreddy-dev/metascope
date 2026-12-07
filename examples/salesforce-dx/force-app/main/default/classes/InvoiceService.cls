public with sharing class InvoiceService {
    public static Invoice__c createDraft(String customerName) {
        Invoice__c invoice = new Invoice__c();
        invoice.Customer_Name__c = customerName;
        invoice.Status__c = 'Draft';
        insert invoice;
        return invoice;
    }
}
