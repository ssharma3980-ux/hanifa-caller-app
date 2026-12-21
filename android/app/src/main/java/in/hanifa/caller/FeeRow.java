package in.hanifa.caller;

import java.time.LocalDate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class FeeRow {
    private static final Pattern MOBILE=Pattern.compile("(?<![0-9])(?:[+]?91[ -]?|0)?([6-9][0-9]{4}[ -]?[0-9]{5})(?![0-9])");
    private static final Pattern DATE=Pattern.compile("\\b([0-9]{1,4})[./-]([0-9]{1,2})[./-]([0-9]{1,4})\\b");
    private static final Pattern GRADE=Pattern.compile("(?i)\\b(?:class *|grade *)?(1[0-2]|[1-9]) *([A-H])\\b");
    String name="", grade="", phone="", amount="", date="", source;
    FeeRow(String line){
        source=line;
        Matcher mobile=MOBILE.matcher(line);
        if(!mobile.find())return;
        phone=Phone.normalize(mobile.group());
        int start=mobile.start();
        String before=line.substring(0,start).replaceFirst("^\\s*[0-9]{1,4}[.) ]+","").trim();
        String after=line.substring(mobile.end());
        if(mobile.find()){phone="";return;}
        Matcher dateMatch=DATE.matcher(line);
        if(dateMatch.find()){
            int a=Integer.parseInt(dateMatch.group(1)), b=Integer.parseInt(dateMatch.group(2)), c=Integer.parseInt(dateMatch.group(3));
            try{
                LocalDate d=a>1999?LocalDate.of(a,b,c):LocalDate.of(c,b,a);
                if(d.getYear()>=2000 && d.getYear()<=2100)date=d.toString();
            }catch(java.time.DateTimeException ignored){}
            after=after.replace(dateMatch.group()," ");
            before=before.replace(dateMatch.group()," ");
        }
        Matcher g=GRADE.matcher(before);
        if(g.find()){
            grade=g.group(1)+" "+g.group(2).toUpperCase(java.util.Locale.ROOT);
            before=before.substring(0,g.start());
        }
        name=before.replaceAll("[|:,]+"," ").trim();
        if(name.matches(".*[0-9].*"))name="";
        Matcher value=Pattern.compile("(?<![0-9.])([0-9][0-9,]*)(?:[.]00)?(?![0-9.])").matcher(after);
        if(value.find()){
            String n=value.group(1).replace(",","");
            if(!value.find()&&n.length()<8)amount=n;
        }
    }
}
