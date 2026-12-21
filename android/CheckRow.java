package in.hanifa.caller;
public class CheckRow {
    public static void main(String[] args){
        FeeRow row=new FeeRow("1. Sample Student 8A 98765 43210 12,500 31/12/2026");
        if(!"Sample Student".equals(row.name)||!"8 A".equals(row.grade)||!"12500".equals(row.amount)
            ||!"+919876543210".equals(row.phone)||!"2026-12-31".equals(row.date))throw new AssertionError();
        if(!new FeeRow("Name 9876543210 9999999999").phone.isEmpty())throw new AssertionError();
        if(!new FeeRow("Name 9876543210 500 31/02/2026").date.isEmpty())throw new AssertionError();
    }
}
