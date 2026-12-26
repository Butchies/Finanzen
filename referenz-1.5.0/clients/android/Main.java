package de.butchies.gezeiten;
import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.net.Uri;
import android.widget.*;
import java.net.URI;

public class Main extends Activity {
 public void onCreate(Bundle state){
  super.onCreate(state);
  LinearLayout layout=new LinearLayout(this); layout.setOrientation(1);
  int pad=(int)(24*getResources().getDisplayMetrics().density);layout.setPadding(pad,pad,pad,pad);
  TextView title=new TextView(this);title.setText("Gezeiten");title.setTextSize(32);layout.addView(title);
  TextView label=new TextView(this);label.setText("HTTPS-Adresse deines Finanz-Servers");layout.addView(label);
  EditText address=new EditText(this);address.setSingleLine();address.setInputType(17);
  address.setText(getPreferences(0).getString("server","https://DEINE-ADRESSE.duckdns.org:8931"));layout.addView(address);
  Button open=new Button(this);open.setText("Finanzkonto öffnen");layout.addView(open);
  open.setOnClickListener(new android.view.View.OnClickListener(){public void onClick(android.view.View v){try{
   URI url=new URI(address.getText().toString().trim());
   if(!"https".equalsIgnoreCase(url.getScheme())||url.getHost()==null||url.getRawUserInfo()!=null)throw new IllegalArgumentException();
   startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url.toASCIIString())).addCategory(Intent.CATEGORY_BROWSABLE));
   getPreferences(0).edit().putString("server",url.toASCIIString()).apply();
  }catch(Exception e){address.setError("Gültige HTTPS-Adresse und installierten Browser prüfen.");}}});
  setContentView(layout);
 }
}
