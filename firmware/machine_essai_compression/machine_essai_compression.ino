// Machine d'essai de compression - Arduino Mega
//
// L'Arduino exécute les commandes reçues du PC (115200 bauds, une par ligne) :
//   L0 50.0     longueur initiale en mm, puis tare
//   CALIB       descente jusqu'au contact, puis zéro
//   STEP 0.5    avance de 0,5 mm et renvoie "déformation,force_kg"
//   MOVE -10    déplacement sans mesure
//   HOME        montée au fin de course
//   SPEED 6     vitesse en mm/min
//   TARE, STATUS
//   S ou !      arrêt du mouvement
// Les lignes qui commencent par # sont des messages.

#include "HX711.h"

// Capteur de force
#define LOADCELL_DOUT_PIN  20
#define LOADCELL_SCK_PIN   21

// Moteur pas à pas
#define PIN_ENABLE   4
#define PIN_DIR      2
#define PIN_STEP     3

// Fin de course haut (capteur sur pin 13)
#define PIN_LIMIT_TOP 13

// Mécanique
const float PULSE_PER_REV   = 1600.0;  // micropas/tour (réglage driver)
const float SCREW_PITCH     = 0.67;    // mm/tour de la vis
const float STEPS_PER_MM    = PULSE_PER_REV / SCREW_PITCH; // pas/mm = ~2388

// Vitesse moteur (délai entre impulsions en µs)
// Augmenter = plus lent | Diminuer = plus rapide (min ~500 µs)
int MOTOR_SPEED_US = 2000;  // valeur par défaut

// Vitesse de montée jusqu'au fin de course
const int HOMING_SPEED_US = 2000;

// Vitesse de calibrage
const int CALIB_SPEED_US = 4000;

// Limite de course maximale (mm)
const float MAX_DISPLACEMENT_MM = 150.0;

// Nombre maximum de micro-pas pendant le calibrage
// 150mm * 2388 pas/mm = ~358200 pas max
const long  MAX_CALIB_STEPS = 360000;

HX711 scale;
float calibration_factor = 960.0;

const int MA_BUFFER_SIZE = 20;
int   MA_window    = 5;
float ma_buffer[MA_BUFFER_SIZE];
int   ma_index     = 0;
bool  buffer_filled = false;

float  L0             = 0.0;    // longueur initiale (mm), commande L0
float  total_displ    = 0.0;    // déplacement cumulé (mm)

// Seuil détection contact (calibrage zéro) en kg
float CALIB_THRESHOLD   = 3;

bool stop_flag = false;

void resetSensorBuffer() {
  ma_index      = 0;
  buffer_filled = false;
  for (int i = 0; i < MA_BUFFER_SIZE; i++) ma_buffer[i] = 0;
}

// Fin de course haut
bool isTopLimitPressed() {
  return digitalRead(PIN_LIMIT_TOP) == LOW;
}

float medianFilter(int samples = 4) {
  float values[15];
  if (samples > 15) samples = 15;
  for (int i = 0; i < samples; i++) {
    values[i] = scale.get_units(1);
    delay(5);
  }
  // Tri à bulles
  for (int i = 0; i < samples - 1; i++)
    for (int j = i + 1; j < samples; j++)
      if (values[j] < values[i]) {
        float t = values[i]; values[i] = values[j]; values[j] = t;
      }
  return values[samples / 2];
}

float movingAverage(float new_value) {
  if (MA_window > MA_BUFFER_SIZE) MA_window = MA_BUFFER_SIZE;
  ma_buffer[ma_index] = new_value;
  ma_index++;
  if (ma_index >= MA_window) { ma_index = 0; buffer_filled = true; }
  int count = buffer_filled ? MA_window : ma_index;
  float sum = 0;
  for (int i = 0; i < count; i++) sum += ma_buffer[i];
  return (count > 0) ? (sum / count) : new_value;
}

float readForce() {
  scale.set_scale(calibration_factor);
  return movingAverage(medianFilter(4));
}

// Déplacement en mm (positif = descente, négatif = montée)
long moveMotorMM(float mm) {
  long steps = (long)(mm * STEPS_PER_MM);
  if (steps == 0) return 0;

  // Vérifier la limite de course
  float projected = total_displ + mm;
  if (projected > MAX_DISPLACEMENT_MM || projected < -MAX_DISPLACEMENT_MM) {
    Serial.println("# ERREUR: Limite de course atteinte!");
    return 0;
  }

  // Vérifier fin de course haut si on monte
  if (mm < 0 && isTopLimitPressed()) {
    Serial.println("# ERREUR: Fin de course haut active!");
    return 0;
  }

  digitalWrite(PIN_DIR, steps > 0 ? HIGH : LOW);
  stop_flag = false;

  long steps_done = 0;
  for (long n = 0; n < abs(steps); n++) {
    // Vérifier si un arrêt ou changement de vitesse est demandé
    if (Serial.available()) {
      String cmd = Serial.readStringUntil('\n');
      cmd.trim();
      if (cmd == "!" || cmd.equalsIgnoreCase("S")) {
        stop_flag = true;
        Serial.println("# STOP recu pendant deplacement");
        break;
      }
      // Permettre le changement de vitesse en temps réel
      else if (cmd.startsWith("SPEED ")) {
        float v_mm_min = cmd.substring(6).toFloat();
        if (v_mm_min > 0.1) {
          long delay_us = (long)(30000000.0 / (v_mm_min * STEPS_PER_MM));
          if (delay_us < 50) delay_us = 50;
          MOTOR_SPEED_US = (int)delay_us;
          Serial.println("# SPEED OK (live): " + String(v_mm_min, 1) + " mm/min");
        }
      }
    }

    // Vérifier fin de course haut en montée
    if (mm < 0 && isTopLimitPressed()) {
      Serial.println("# Fin de course haut atteint pendant deplacement");
      break;
    }

    digitalWrite(PIN_STEP, HIGH);
    delayMicroseconds(MOTOR_SPEED_US);
    digitalWrite(PIN_STEP, LOW);
    delayMicroseconds(MOTOR_SPEED_US);
    steps_done++;
  }
  return steps_done;
}

void setup() {
  Serial.begin(115200);

  while (!Serial) {}

  // Moteur
  pinMode(PIN_ENABLE, OUTPUT);
  pinMode(PIN_DIR,    OUTPUT);
  pinMode(PIN_STEP,   OUTPUT);
  pinMode(PIN_LIMIT_TOP, INPUT_PULLUP);  // Fin de course haut
  digitalWrite(PIN_ENABLE, LOW);  // LOW = driver activé

  // Capteur HX711
  scale.begin(LOADCELL_DOUT_PIN, LOADCELL_SCK_PIN);
  scale.set_scale(calibration_factor);
  scale.tare();

  Serial.println("# INIT OK - Arduino pret et ecoute Python");
  Serial.print("# STEPS_PER_MM = "); Serial.println(STEPS_PER_MM, 1);
  Serial.print("# Fin de course = "); Serial.println(isTopLimitPressed() ? "ACTIVE" : "INACTIVE");
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    // L0 50.0
    // Configure la longueur initiale et remet tout à zéro
    if (cmd.startsWith("L0 ")) {
      L0 = cmd.substring(3).toFloat();
      total_displ = 0.0;
      stop_flag = false;
      // Réactiver le driver moteur (peut avoir été désactivé par STOP)
      digitalWrite(PIN_ENABLE, LOW);  // LOW = driver activé
      scale.tare();
      resetSensorBuffer();
      Serial.println("# L0 Configure: " + String(L0) + " mm. Tare Ok.");
    }

    // STEP 0.5
    // Déplace le moteur, lit la force, renvoie "strain,force_kg"
    else if (cmd.startsWith("STEP ")) {
      float step_mm = cmd.substring(5).toFloat();

      // Réactiver le driver moteur (peut avoir été désactivé par STOP)
      digitalWrite(PIN_ENABLE, LOW);

      // Déplacement moteur (retourne les pas réellement effectués)
      long steps_done = moveMotorMM(step_mm);

      // Calculer le déplacement réel basé sur les pas effectués
      float actual_mm = (float)steps_done / STEPS_PER_MM;
      if (step_mm < 0) actual_mm = -actual_mm;  // Préserver le signe
      total_displ += actual_mm;

      // Stabilisation mécanique
      delay(200);

      // Lecture force filtrée
      float force_kg = readForce();

      // Calcul de la déformation (strain = déplacement / L0)
      float strain = 0.0;
      if (L0 > 0.0) {
        strain = total_displ / L0;  // ε = ΔL / L0
      } else {
        strain = total_displ;       // repli si L0 non configuré
      }

      // Exemple : "0.020000,15.2000"
      Serial.print(strain, 6);
      Serial.print(",");
      Serial.println(force_kg, 4);
    }

    // TARE
    // Tare manuelle
    else if (cmd.equalsIgnoreCase("TARE")) {
      scale.tare();
      resetSensorBuffer();
      Serial.println("# Tare manuelle OK");
    }

    // CALIB
    // Descente lente jusqu'au contact, puis tare au point zéro
    else if (cmd.equalsIgnoreCase("CALIB")) {
      Serial.println("# Demarrage calibrage hardware...");

      // Tare initiale
      scale.tare();
      resetSensorBuffer();
      delay(500);

      float ref_force = readForce();
      bool  found     = false;
      const int STEPS_PER_ITER = max(1, (int)(0.5 * STEPS_PER_MM)); // 0.5mm par iteration
      long total_calib_steps = 0;  // Compteur de sécurité

      while (!found) {
        // Vérifier la limite de pas
        if (total_calib_steps >= MAX_CALIB_STEPS) {
          Serial.println("# CALIB FAIL: Limite de course atteinte sans contact");
          break;
        }

        // Descente micro-incrémentale
        digitalWrite(PIN_DIR, HIGH);
        for (int s = 0; s < STEPS_PER_ITER; s++) {
          digitalWrite(PIN_STEP, HIGH); delayMicroseconds(MOTOR_SPEED_US);
          digitalWrite(PIN_STEP, LOW);  delayMicroseconds(MOTOR_SPEED_US);
          total_calib_steps++;
        }

        if (Serial.available()) {
          String cmd = Serial.readStringUntil('\n');
          cmd.trim();
          if (cmd == "!" || cmd.equalsIgnoreCase("S")) {
            stop_flag = true;
            Serial.println("# CALIB ANNULE");
            break;
          }
          // Permettre le changement de vitesse en temps reel pendant CALIB
          else if (cmd.startsWith("SPEED ")) {
            float v_mm_min = cmd.substring(6).toFloat();
            if (v_mm_min > 0.1) {
              long delay_us = (long)(30000000.0 / (v_mm_min * STEPS_PER_MM));
              if (delay_us < 50) delay_us = 50;
              MOTOR_SPEED_US = (int)delay_us;
              Serial.println("# SPEED OK (live): " + String(v_mm_min, 1) + " mm/min");
            }
          }
        }

        // Lecture force et détection contact
        float f = readForce();
        float delta = f - ref_force;

        float calib_mm = (float)total_calib_steps / STEPS_PER_MM;
        Serial.print("# CALIB avance: ");
        Serial.print(calib_mm, 2);
        Serial.print("mm, delta_force=");
        Serial.println(delta, 3);

        if (delta >= CALIB_THRESHOLD) {
          found = true;
          // Tare au point de contact = origine de mesure
          scale.tare();
          resetSensorBuffer();
          total_displ = 0.0;
          float calib_mm = (float)total_calib_steps / STEPS_PER_MM;
          Serial.print("# CALIB OK apres ");
          Serial.print(calib_mm, 1);
          Serial.println("mm");
        }
      }
    }

    // ! ou S
    else if (cmd == "!" || cmd.equalsIgnoreCase("S")) {
      stop_flag = true;
      Serial.println("# STOP recu - Arret immediat");
    }

    // SPEED 5.0
    // Modifie la vitesse de deplacement dynamiquement (en mm/min)
    else if (cmd.startsWith("SPEED ")) {
      float v_mm_min = cmd.substring(6).toFloat();
      if (v_mm_min <= 0.1) v_mm_min = 0.1; // eviter div par zero
      // Formule generique utilisant STEPS_PER_MM :
      // V mm/min -> V/60 mm/s -> V/60 * STEPS_PER_MM steps/s
      // Periode par step = 60 / (V * STEPS_PER_MM) secondes
      // delayMicroseconds appele 2x par step (HIGH+LOW)
      // donc MOTOR_SPEED_US = 30000000 / (V * STEPS_PER_MM)
      long delay_us = (long)(30000000.0 / (v_mm_min * STEPS_PER_MM));
        if (delay_us < 50) delay_us = 50;   // Limite physique driver

      MOTOR_SPEED_US = (int)delay_us;
      Serial.println("# SPEED OK: V=" + String(v_mm_min, 1) + " mm/min, delay=" + String(MOTOR_SPEED_US) + " us");
    }

    // MOVE -10.0
    // Mouvement purement mecanique sans lecture de force ni logs
    else if (cmd.startsWith("MOVE ")) {
      float delta_mm = cmd.substring(5).toFloat();

      // Reactiver le driver au cas où
      digitalWrite(PIN_ENABLE, LOW);

      // Sécurité fin de course si montée
      if (delta_mm < 0 && isTopLimitPressed()) {
        total_displ = 0.0;  // On est au fin de course = position 0
        Serial.println("# MOVE OK LIMIT. Pos=0.00 mm");
      } else {
        long steps_done = moveMotorMM(delta_mm);
        float actual_mm = (float)steps_done / STEPS_PER_MM;
        if (delta_mm < 0) actual_mm = -actual_mm;

        total_displ += actual_mm;

        // Vérifier si le fin de course a été atteint pendant le mouvement
        if (isTopLimitPressed()) {
          total_displ = 0.0;
          Serial.println("# MOVE OK LIMIT. Pos=0.00 mm");
        } else {
          Serial.println("# MOVE OK. Pos=" + String(total_displ, 2) + " mm");
        }
      }
    }

    // HOME
    // Montee auto jusqu'au fin de course
    else if (cmd.equalsIgnoreCase("HOME")) {
      if (isTopLimitPressed()) {
        Serial.println("# HOME: Fin de course deja active.");
        total_displ = 0.0;
      } else {
        Serial.println("# HOME: Montee vers fin de course...");
        stop_flag = false;
        digitalWrite(PIN_DIR, LOW); // montee

        while (!isTopLimitPressed()) {
          if (Serial.available()) {
            String cmd = Serial.readStringUntil('\n');
            cmd.trim();
            if (cmd == "!" || cmd.equalsIgnoreCase("S")) {
              stop_flag = true;
              Serial.println("# HOME interrompu.");
              break;
            }
            // Permettre le changement de vitesse en temps reel pendant HOME
            else if (cmd.startsWith("SPEED ")) {
              float v_mm_min = cmd.substring(6).toFloat();
              if (v_mm_min > 0.1) {
                long delay_us = (long)(30000000.0 / (v_mm_min * STEPS_PER_MM));
                if (delay_us < 50) delay_us = 50;
                MOTOR_SPEED_US = (int)delay_us;
                Serial.println("# SPEED OK (live): " + String(v_mm_min, 1) + " mm/min");
              }
            }
          }
          digitalWrite(PIN_STEP, HIGH);
          delayMicroseconds(MOTOR_SPEED_US);
          digitalWrite(PIN_STEP, LOW);
          delayMicroseconds(MOTOR_SPEED_US);
        }

        if (!stop_flag && isTopLimitPressed()) {
          total_displ = 0.0;
          Serial.println("# HOME OK. Position zero.");
        }
      }
    }

    // STATUS
    else if (cmd.equalsIgnoreCase("STATUS")) {
      int lim = isTopLimitPressed() ? 1 : 0;
      Serial.println("# STATUS LIMIT=" + String(lim));
    }

    // Commande inconnue
    else {
      Serial.println("# CMD INCONNUE: " + cmd);
    }
  }
}

