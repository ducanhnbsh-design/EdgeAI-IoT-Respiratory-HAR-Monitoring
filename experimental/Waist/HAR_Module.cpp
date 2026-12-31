#include "features.h"
#include "HAR_Module.h"
#include "micromlgen_XGB_9acts_groupkfold.h"
Eloquent::ML::Port::XGBClassifier model_XGB;

const int WINDOW_SIZE = 200, OVERLAP_SIZE = 0;
float window_x[WINDOW_SIZE], window_y[WINDOW_SIZE], window_z[WINDOW_SIZE];
float vector_feature[24];
uint16_t c_data = 0;
String human_act[] = {"LY", "SI", "ST", "WA", "JO", "WS", "CR", "SL", "FA"};
String pre_act = "", tem_act = "", cur_act = "";
boolean LoopActivity = false;
String activity = "Unknown";
String state = "Normal";

void setupHAR() {
  activity = "Unknown";
  state = "Normal";
  c_data = 0;
}

void processHARData(float accX, float accY, float accZ) {
  if (c_data < WINDOW_SIZE) {
    window_x[c_data] = accX;
    window_y[c_data] = accY;
    window_z[c_data] = accZ;
    c_data++;
}

  if (c_data >= WINDOW_SIZE) {
    extractFeatures(window_x, window_y, window_z, vector_feature, WINDOW_SIZE);
    int num_ = model_XGB.predict(vector_feature);
    String new_act = human_act[num_];

    if (pre_act == "ST" && tem_act == "" && (new_act == "WA" || new_act == "JO" || cur_act == "WS" || cur_act == "CR" || cur_act == "SL")) {
      tem_act = new_act; cur_act = pre_act;
    } else if (tem_act == new_act && (new_act == "WA" || new_act == "JO" || cur_act == "WS" || cur_act == "CR" || cur_act == "SL")) {
      cur_act = tem_act; tem_act = "";
    } else {
      cur_act = new_act; tem_act = "";
    }
    if (pre_act == "FA" && cur_act == "LY") { cur_act = "FL"; LoopActivity = true; }
    if ((pre_act == "LY" || pre_act == "SI") && (cur_act == "WA" || cur_act == "JO" || cur_act == "WS" || cur_act == "CR" || cur_act == "SL" || cur_act == "FA" || cur_act == "FL")) {
      cur_act = pre_act;
    }
    if (LoopActivity && cur_act != "FL") { cur_act = "FL"; LoopActivity = false; }

    activity = cur_act;
    state = (activity == "FA" || activity == "FL") ? "Alert" : "Normal";
    Serial.print("[HAR] Pre: "); Serial.print(pre_act.length() ? pre_act : "NL");
       Serial.print(" | New: "); Serial.print(new_act);
       Serial.print(" | Tem: "); Serial.print(tem_act.length() ? tem_act : "NL");
    Serial.print(" -> Final: "); Serial.print(cur_act); Serial.print(" | State: "); Serial.println(state);

    pre_act = cur_act;
    c_data = 0;
    memset(window_x, 0, sizeof(window_x));
    memset(window_y, 0, sizeof(window_y));
    memset(window_z, 0, sizeof(window_z));
  }
}

String getActivity() { return activity; }
String getState() { return state; }
