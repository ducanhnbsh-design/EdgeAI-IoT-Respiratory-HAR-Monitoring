#include <math.h>
#include <string.h>
#include <ArduinoSort.h>
#include "features.h"

void extractFeatures(float* x, float* y, float* z, float* f, int n) {
  f[0] = findMean(x, n);          f[1] = findMean(y, n);          f[2] = findMean(z, n);
  f[3] = findSD(x, n);            f[4] = findSD(y, n);            f[5] = findSD(z, n);
  f[6] = findRMS(x, n);           f[7] = findRMS(y, n);           f[8] = findRMS(z, n);
  f[9] = findMax(x, n);           f[10] = findMax(y, n);          f[11] = findMax(z, n);
  f[12] = findMin(x, n);          f[13] = findMin(y, n);          f[14] = findMin(z, n);
  f[15] = findRange(x, n);        f[16] = findRange(y, n);        f[17] = findRange(z, n);
  f[18] = findMedian(x, n);       f[19] = findMedian(y, n);       f[20] = findMedian(z, n);
  f[21] = findIQR(x, n, 75, 25);  f[22] = findIQR(y, n, 75, 25);  f[23] = findIQR(z, n, 75, 25);
}

float findMean(float *arr, long n) {
  float sum = 0.0;
  for (int i = 0; i < n; i++) sum += arr[i];
  return sum / n;
}

float findSD(float *arr, long n) {
  float mean = findMean(arr, n), sum = 0.0;
  for (int i = 0; i < n; i++) {
    float d = arr[i] - mean;
    sum += d * d;
  }
  return sqrt(sum / n);
}

float findRMS(float *arr, long n) {
  float sum = 0.0;
  for (int i = 0; i < n; i++) sum += arr[i] * arr[i];
  return sqrt(sum / n);
}

float findMax(float *arr, long n) {
  float m = arr[0];
  for (long i = 1; i < n; i++) if (arr[i] > m) m = arr[i];
  return m;
}

float findMin(float *arr, long n) {
  float m = arr[0];
  for (long i = 1; i < n; i++) if (arr[i] < m) m = arr[i];
  return m;
}

float findRange(float *arr, long n) {
  return findMax(arr, n) - findMin(arr, n);
}

float findMedian(float *arr, long n) {
  float temp[n];
  memcpy(temp, arr, sizeof(float) * n);
  sortArray(temp, n);
  return (n % 2 == 0) ? (temp[n/2 - 1] + temp[n/2]) / 2.0 : temp[n/2];
}

float findIQR(float *arr, long n, int q3, int q1) {
  float temp[n];
  memcpy(temp, arr, sizeof(float) * n);
  sortArray(temp, n);
  float p1 = (q1 / 100.0) * (n - 1);
  float p3 = (q3 / 100.0) * (n - 1);
  int i1 = floor(p1), i3 = floor(p3);
  float ql = temp[i1] + (p1 - i1) * (temp[i1 + 1] - temp[i1]);
  float qh = temp[i3] + (p3 - i3) * (temp[i3 + 1] - temp[i3]);
  return qh - ql;
}
