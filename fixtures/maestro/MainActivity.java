package dev.uiinspector.fixture;
import android.app.Activity;
import android.os.Bundle;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Button;
public final class MainActivity extends Activity {
  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    LinearLayout layout=new LinearLayout(this);
    layout.setOrientation(LinearLayout.VERTICAL);
    layout.setPadding(24,24,24,24);
    TextView title=new TextView(this);
    title.setText("Inspector fixture");
    title.setTextSize(24);
    Button action=new Button(this);
    action.setText("Change state");
    action.setOnClickListener(v -> title.setText("Changed"));
    layout.addView(title);
    layout.addView(action);
    setContentView(layout);
  }
}
