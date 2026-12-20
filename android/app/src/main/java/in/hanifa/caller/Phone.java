package in.hanifa.caller;

final class Phone {
    private Phone() {}
    static String normalize(String input) {
        if (input == null || input.length() > 32) return "";
        String n = input.replaceAll("[ ()-]", "");
        if (n.matches("[6-9][0-9]{9}")) return "+91" + n;
        if (n.matches("0[6-9][0-9]{9}")) return "+91" + n.substring(1);
        if (n.matches("91[6-9][0-9]{9}")) return "+" + n;
        return n.matches("[+][1-9][0-9]{7,14}") ? n : "";
    }
}
