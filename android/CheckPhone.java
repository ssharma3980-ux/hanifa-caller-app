package in.hanifa.caller;

public final class CheckPhone {
    public static void main(String[] args) {
        for (String raw : new String[]{"98765 43210","09876543210","919876543210","+91-9876543210"})
            if (!Phone.normalize(raw).equals("+919876543210")) throw new AssertionError(raw);
        if (!Phone.normalize("+1 (202) 555-0123").equals("+12025550123")) throw new AssertionError();
        for (String raw : new String[]{null,"","100","112","*123#","tel:9876543210","+12025550123,1",
                                       "+12025550123;1","1234567890123456789","9876543210\n"})
            if (!Phone.normalize(raw).isEmpty()) throw new AssertionError(raw);
        System.out.println("Android phone checks passed");
    }
}
