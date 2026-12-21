package in.hanifa.caller;

import android.content.ContentResolver;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Rect;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.util.*;
import java.io.*;

final class Scan {
    private static void recognize(Bitmap bmp,TextRecognizer engine,List<FeeRow> rows) throws Exception {
        Text text=Tasks.await(engine.process(InputImage.fromBitmap(bmp,0)));
        List<Text.Line> lines=new ArrayList<>();
        for(Text.TextBlock block:text.getTextBlocks())
            for(Text.Line l:block.getLines())if(l.getBoundingBox()!=null)lines.add(l);
        lines.sort(Comparator.comparingInt(l->l.getBoundingBox().centerY()));
        for(int i=0;i<lines.size();){
            Rect first=lines.get(i).getBoundingBox();
            List<Text.Line> group=new ArrayList<>();
            while(i<lines.size()&&lines.get(i).getBoundingBox().centerY()-first.centerY()<=Math.max(5,first.height()/2))
                group.add(lines.get(i++));
            group.sort(Comparator.comparingInt(l->l.getBoundingBox().left));
            StringBuilder s=new StringBuilder();
            for(Text.Line l:group)s.append(l.getText()).append(' ');
            FeeRow row=new FeeRow(s.toString().trim());
            if(!row.phone.isEmpty())rows.add(row);
        }
    }
    static List<FeeRow> read(ContentResolver cr,Uri uri,File cache) throws Exception {
        List<FeeRow> rows=new ArrayList<>();
        TextRecognizer engine=TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        File tmp=File.createTempFile("fee",".bin",cache);
        try{
            try(InputStream in=cr.openInputStream(uri);OutputStream out=new FileOutputStream(tmp)){
                byte[] buf=new byte[16384];int total=0;
                for(int n;(n=in.read(buf))!=-1;){
                    if((total+=n)>15000000)throw new IOException("File too large");
                    out.write(buf,0,n);
                }
            }
            boolean pdf;
            try(FileInputStream stream=new FileInputStream(tmp)){
                byte[] header=new byte[5];
                pdf=stream.read(header)==5&&new String(header,"US-ASCII").equals("%PDF-");
            }
            if(pdf){
                try(PdfRenderer renderer=new PdfRenderer(ParcelFileDescriptor.open(tmp,ParcelFileDescriptor.MODE_READ_ONLY))){
                    if(renderer.getPageCount()>10)throw new IOException("Too many pages");
                    for(int p=0;p<renderer.getPageCount();p++){
                        try(PdfRenderer.Page page=renderer.openPage(p)){
                            float scale=2500f/Math.max(page.getWidth(),page.getHeight());
                            Bitmap b=Bitmap.createBitmap(Math.max(1,(int)(page.getWidth()*scale)),
                                Math.max(1,(int)(page.getHeight()*scale)),Bitmap.Config.ARGB_8888);
                            b.eraseColor(0xffffffff);
                            try{page.render(b,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);recognize(b,engine,rows);}
                            finally{b.recycle();}
                        }
                    }
                }
            }else{
                BitmapFactory.Options opts=new BitmapFactory.Options();opts.inJustDecodeBounds=true;
                BitmapFactory.decodeFile(tmp.getPath(),opts);
                opts.inJustDecodeBounds=false;opts.inSampleSize=1;
                while(Math.max(opts.outWidth,opts.outHeight)/opts.inSampleSize>3000)opts.inSampleSize*=2;
                Bitmap b=BitmapFactory.decodeFile(tmp.getPath(),opts);
                if(b==null)throw new IOException("Cannot decode image");
                try{recognize(b,engine,rows);}finally{b.recycle();}
            }
        }finally{tmp.delete();engine.close();}
        return rows;
    }
}
