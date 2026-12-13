import os
import sqlite3
import pandas as pd
import json
import time
import glob
from google import genai
from google.genai import types

# Brand mapping for campaign briefs
CAMPAIGN_BRAND_MAP = {
    'campaign_01': 'ikea',
    'campaign_02': 'target', # or best-buy
    'campaign_03': 'starbucks',
    'campaign_04': 'cadbury',
    'campaign_05': 'postman',
    'campaign_06': 'att',
    'campaign_07': 'dailyobjects',
    'campaign_08': 'apple',
    'campaign_09': 'samsung',
    'campaign_10': 'nvidia',
    'campaign_11': 'barnes-and-noble',
    'campaign_12': 'ramp',
    'campaign_13': 'fanout',
    'campaign_14': 'draftkings',
    'campaign_15': 'red-bull',
    'campaign_16': 'amul',
    'campaign_17': 'renault',
    'campaign_18': 'amazon',
    'campaign_19': 'flipkart',
    'campaign_20': 'nike',
    'campaign_21': 'puma',
    'campaign_22': 'chagee',
    'campaign_23': 'stripe',
    'campaign_24': 'lovable',
    'campaign_25': 'jbl',
    'campaign_26': 'bose',
    'campaign_27': 'hersheys',
    'campaign_28': 'linkedin',
    'campaign_29': 'cursor',
    'campaign_30': 'github',
}

def get_db_connection(db_name):
    return sqlite3.connect(os.path.join('dataset', db_name))

def fetch_case_data(case_id, campaign_id, as_of):
    data = {}
    # 1. Campaign brief
    brand = CAMPAIGN_BRAND_MAP.get(campaign_id, '')
    brief_path = os.path.join('dataset', 'campaign_briefs', f'{brand}.md')
    if os.path.exists(brief_path):
        with open(brief_path, 'r', encoding='utf-8') as f:
            data['brief'] = f.read()
    else:
        data['brief'] = ''

    # 2. Case scopes
    conn = get_db_connection('case_scopes.sqlite')
    scopes_df = pd.read_sql("SELECT * FROM case_scopes WHERE case_id = ?", conn, params=(case_id,))
    conn.close()
    data['scopes'] = scopes_df.to_dict(orient='records')
    scope_ids = scopes_df['scope_id'].tolist()

    # 3. Deliveries and reports up to as_of
    if scope_ids:
        placeholders = ','.join(['?'] * len(scope_ids))
        
        conn_deliv = get_db_connection('delivery_report.sqlite')
        deliv_df = pd.read_sql(f"SELECT * FROM delivery_report WHERE scope_id IN ({placeholders}) AND delivery_date <= ?", conn_deliv, params=scope_ids + [as_of])
        conn_deliv.close()
        data['deliveries'] = deliv_df.to_dict(orient='records')
        delivery_ids = deliv_df['delivery_id'].tolist()

        if delivery_ids:
            deliv_placeholders = ','.join(['?'] * len(delivery_ids))
            
            conn_out = get_db_connection('outcome_reports.sqlite')
            out_df = pd.read_sql(f"SELECT * FROM outcome_reports WHERE delivery_id IN ({deliv_placeholders}) AND reported_on <= ?", conn_out, params=delivery_ids + [as_of])
            conn_out.close()
            data['outcomes'] = out_df.to_dict(orient='records')

            conn_sec = get_db_connection('secondary_reports.sqlite')
            sec_df = pd.read_sql(f"SELECT * FROM secondary_reports WHERE delivery_id IN ({deliv_placeholders}) AND reported_on <= ?", conn_sec, params=delivery_ids + [as_of])
            conn_sec.close()
            data['secondary_reports'] = sec_df.to_dict(orient='records')

            conn_ab = get_db_connection('ab_tests.sqlite')
            ab_df = pd.read_sql(f"SELECT * FROM ab_tests WHERE delivery_id IN ({deliv_placeholders}) AND reported_on <= ?", conn_ab, params=delivery_ids + [as_of])
            conn_ab.close()
            data['ab_tests'] = ab_df.to_dict(orient='records')

            conn_vid = get_db_connection('video_segment_metrics.sqlite')
            vid_df = pd.read_sql(f"SELECT * FROM video_segment_metrics WHERE delivery_id IN ({deliv_placeholders}) AND reported_on <= ?", conn_vid, params=delivery_ids + [as_of])
            conn_vid.close()
            data['video_segments'] = vid_df.to_dict(orient='records')
        else:
            data['outcomes'] = []
            data['secondary_reports'] = []
            data['ab_tests'] = []
            data['video_segments'] = []

        conn_limits = get_db_connection('ad_limits.sqlite')
        limits_df = pd.read_sql(f"SELECT * FROM ad_limits WHERE scope_id IN ({placeholders}) AND reported_on <= ?", conn_limits, params=scope_ids + [as_of])
        conn_limits.close()
        data['ad_limits'] = limits_df.to_dict(orient='records')
    else:
        data['deliveries'] = []
        data['outcomes'] = []
        data['secondary_reports'] = []
        data['ab_tests'] = []
        data['video_segments'] = []
        data['ad_limits'] = []

    # 4. Ads
    conn_ads = get_db_connection('ads.sqlite')
    ads_df = pd.read_sql("SELECT * FROM ads WHERE campaign_id = ?", conn_ads, params=(campaign_id,))
    conn_ads.close()
    data['ads'] = ads_df.to_dict(orient='records')

    return data
