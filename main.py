from utils import add_change_category, add_commune_values, hist_scrap, unpivot_ls_communes

if __name__ == "__main__":
    df_scrape = hist_scrap(max_entry=1000, wait_seconds_between_pages=.5)
    df_scrape.to_csv('data/raw/insee_scrap.csv', index=False)

    df_hist = add_change_category(df_scrape)
    df_hist = add_commune_values(df_hist)
    df_hist = unpivot_ls_communes(df_hist)
    df_hist.to_csv('data/processed/insee_scrap.csv', index=False)
