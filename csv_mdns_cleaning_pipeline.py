import os
import pandas as pd
import json
import base64
import re

def consolidate_csvs(input_folder):
    all_dataframes = []
    for file in os.listdir(input_folder):
        if file.endswith(".csv"):
            file_path = os.path.join(input_folder, file)
            print(f"Reading: {file_path}")
            try:
                df = pd.read_csv(file_path, dtype=str, low_memory=False)
                df["SourceFile"] = file
                all_dataframes.append(df)
            except Exception as e:
                print(f"Skipped {file}: {e}")

    if not all_dataframes:
        raise FileNotFoundError("No CSV files found!")

    return pd.concat(all_dataframes, ignore_index=True)


def extract_json_parts(df):
    def safe_to_json(raw_text):
        if pd.isna(raw_text) or not isinstance(raw_text, str):
            return None
        text = re.sub(r"(?<!\\)'", '"', raw_text)
        text = text.replace('None', 'null').replace('True', 'true').replace('False', 'false')
        try:
            return json.loads(text)
        except:
            return None

    def parse_output_json(raw_text):
        data = safe_to_json(raw_text)
        if not data:
            return pd.Series([None, None])

        devices = data.get("Devices", [])
        if not devices:
            return pd.Series([None, None])

        device = devices[0]
        potential = device.get("PotentialAttributes")

        mdns_encoded = device.get("Signatures", {}).get("mDNS", [])
        mdns_decoded = None
        if mdns_encoded:
            try:
                decoded_bytes = base64.b64decode(mdns_encoded[0])
                mdns_decoded = decoded_bytes.decode("utf-8")
            except:
                mdns_decoded = "Invalid base64"

        return pd.Series([
            json.dumps(potential) if potential else None,
            mdns_decoded
        ])

    df[["PotentialAttributes_JSON", "mDNS_JSON"]] = df["outputJson"].apply(parse_output_json)
    return df


if __name__ == "__main__":
    input_folder = r"D:\ADXExplorer\results"
    output_path = r"D:\ADXExplorer\final_output.csv"

    df = consolidate_csvs(input_folder)
    df = extract_json_parts(df)

    drop_json = '{"Traits":{"Brand":{"LG":100},"DeviceSubClass":{"LED":100},"DeviceClass":{"TV":100},"DisplayDeviceType":{"TV":100}},"FormatVersion":1}'

    def normalize_json(x):
        try:
            return json.dumps(json.loads(x), sort_keys=True)
        except:
            return str(x).strip()

    df["norm"] = df["mDNS_JSON"].apply(normalize_json)
    target = normalize_json(drop_json)

    df = df[df["norm"] != target]
    df.drop(columns=["norm"], inplace=True)

    df.to_csv(output_path, index=False)
    print("Saved:", output_path)
