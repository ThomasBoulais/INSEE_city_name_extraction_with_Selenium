from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver import ChromeOptions
import numpy as np
import pandas as pd
import time
import datetime
import re

def hist_scrap(last_update='01/01/2008', max_entry=20000, wait_seconds_between_pages=1):
    """Scrape sur le site INSEE l'historique des évolutions de communes depuis la dernière date de recherche

    Args
    ----------
    last_update : string (format 27/07/2025)
                  date de la dernière recherche pour limiter le nombre d'appel
    max_entry : int (default=10000)
                le nombre max d'entrées à récupérer
    
    Returns
    -------
    pd.DataFrame
        le dataframe contenant les évolutions de communes
    """
    # Ajout d'autorisation d'automatisation de Selenium (sinon risque que le navigateur utilisé détecte et bloque l'automatisation)
    options = ChromeOptions()
    options.add_experimental_option("excludeSwitches", ["enable-automation"])

    # Configuration du bon pilote Selenium
    driver = webdriver.Chrome()

    df = pd.DataFrame(index=['date_deffet', 'commune', 'detail'])
    entry = []
    end = False
    date_comp = datetime.datetime.strptime(last_update, '%d/%m/%Y')
    print(date_comp)

    for ind in range(0,max_entry,100):
        # Accéder à la page
        url = f"https://www.insee.fr/fr/metadonnees/historique-commune?taille=100&debut={ind}"
        # print(f'{ind} - {url}')
        driver.get(url)
        # Attendre que la page se charge complètement
        time.sleep(wait_seconds_between_pages)
        element = driver.find_element(By.ID, "documents").text
        text = element.splitlines()
        # Traitement des 20 entrées par ligne
        for i,line in enumerate(text):
            entry.append(line)
            if i%3 == 2:
                date_deffet = entry[0][-10:]
                date_deffet_comp = datetime.datetime.strptime(date_deffet, '%d/%m/%Y')
                if date_deffet_comp < date_comp:
                    end = True
                    break
                commune = entry[2][10-len(entry[2]):]
                detail = entry[1]
                new_row = pd.DataFrame({'date_deffet':[date_deffet], 'commune':[commune], 'detail':[detail]})
                df = pd.concat([df,new_row],ignore_index=True)
                entry = []
        if end:
            break
    df.drop_duplicates(inplace=True)
    df.dropna(inplace=True)

    return df[['date_deffet', 'commune', 'detail']]

def fill_row(row_cible, com_av_el, com_ap_el):
    """Complète un row avec des valeurs de communes et code postaux avant/après

    Args:
        row_cible (pd.DataFrame): le row à compléter avec les informations
        com_av_el (string): liste des communes avant évolution
        com_ap_el (string): liste des communes après évolution

    Returns:
        row_cible: le row complété
    """
    com_av_val = re.findall(r"([A-Za-zÀ-ÿ'’\- ]+?)(?:\s*[–\(]\s*(\d{5})\)?)?(?=\n|$)", com_av_el)
    com_ap_val = re.findall(r"([A-Za-zÀ-ÿ'’\- ]+?)(?:\s*[–\(]\s*(\d{5})\)?)?(?=\n|$)", com_ap_el)
    try:
        row_cible['commune_avant'] = [com_av_val[0][0]]
    except IndexError:
        row_cible['commune_avant'] = np.nan
    try:
        row_cible['commune_apres'] = [com_ap_val[0][0]]
    except IndexError:
        row_cible['commune_apres'] = np.nan
    try:
        row_cible['cc_avant'] = [com_av_val[0][1]]    
    except IndexError:
        row_cible['cc_avant'] = np.nan
    try:
        if com_ap_val[0][1] != '':
            row_cible['cc_apres'] = [com_ap_val[0][1]]
    except IndexError:
        row_cible['cc_apres'] = row_cible['cc_avant']
    return row_cible

def normalise_name(city_name):
    """Normalise le nom d'une commune

   Args:
        city_name (String): le nom de la commune à normaliser
    
    Returns:
        city_name (String): le nom de la commune normalisé
    """
    return city_name.str.lower()\
            .apply(lambda x: re.sub(r'[àáâäã]', 'a', x))\
            .apply(lambda x: re.sub(r'[éèêë]', 'e', x))\
            .apply(lambda x: re.sub(r'[iîï]', 'i', x))\
            .apply(lambda x: re.sub(r'[ôö]', 'o', x))\
            .apply(lambda x: re.sub(r'[ûüù]', 'u', x))\
            .apply(lambda x: re.sub(r'\-|\'', ' ', x))\
            .str.upper()\
            .apply(lambda x: re.sub(r'\bSAINTES\b', 'STES', x))\
            .apply(lambda x: re.sub(r'\bSAINTE\b', 'STE', x))\
            .apply(lambda x: re.sub(r'\bSAINTS\b', 'STS', x))\
            .apply(lambda x: re.sub(r'\bSAINT\b', 'ST', x))

def add_change_category(df_hist):
    """Dans le DataFrame cible, ajoute la colonne du type de changement de commune

   Args:
        df_hist (DataFrame): le DataFrame contenant le texte détaillant les changements de communes
    
    Returns:
        df_hist (DataFrame): le DataFrame enrichi de la colonne **type_modif**
    """
    df_hist['type_modif'] = df_hist['detail'].apply(lambda x: 'creation' if 'Création de la commune' in x \
                                                  else ('fusion_asso' if 'fusion association' in x \
                                                        else ('devient_deleg' if 'devient commune délégué' in x \
                                                              else ('chgmt_arrond' if "passe de l'arrondissement" in x \
                                                                    else ('retablissement' if 'est rétablie' in x \
                                                                          else ('reste_deleg' if 'reste déléguée au sein' in x \
                                                                                else ('reste_non_deleg' if 'reste commune (chef-lieu) non déléguée au sein' in x \
                                                                                      else ('transfert_cheflieu' if '(transfert de chef-lieu).' in x \
                                                                                          else ('devient_comm_nouv' if ('qui devient' in x and '(commune nouvelle)' in x) \
                                                                                          else ('devient_fusion_simple' if 'qui devient' in x \
                                                                                              else ('devient_simple' if 'devient' in x \
                                                                                                  else ('suppression' if 'est supprimée' in x \
                                                                                                      else ('chgmt_canton' if 'passe du canton d' in x \
                                                                                                            else ('separation' if 'se sépare d' in x \
                                                                                                                  else ('rattache_simple' if 'est rattaché' in x \
                                                                                                                        else ('rattache_fusion' if 'Le rattachement d' in x \
                                                                                                                        else ('fusion_simple' if 'est transformé en fusion simple' in x else '')))))))))))))))))
    return df_hist

def add_commune_values(df_hist):
    """Dans le DataFrame cible, ajoute 2 colonnes listant les communes avant et après changement à partir du type de modif et du détail textuelle des modif

   Args:
        df_hist (DataFrame): le DataFrame contenant les types de modif et détails des modif
    
    Returns:
        df_hist (DataFrame): le DataFrame enrichi des 2 colonnes
    """
    df_hist['commune_avant'] = ''
    df_hist['commune_apres'] = ''

    pattern = r"(?:d\'|l\')?((?:L[ae] |Les |Haut |du )?[a-zA-ZÀ-ÖØ-öø-ÿ\-\']+ \(\d+\))"
    # Type création
    df_hist.loc[df_hist['type_modif']=='creation','commune_avant'] = df_hist[df_hist['type_modif']=='creation']['detail'].apply(lambda x: re.findall(pattern, x))
    df_hist.loc[df_hist['type_modif']=='creation','commune_apres'] = df_hist[df_hist['type_modif']=='creation']['commune']
    # Fusion association - cas unique de Dunkerque – 59183 qui rattache Fort-Mardyck – 59248 et Saint-Pol-sur-Mer – 59540
    df_hist.loc[df_hist['type_modif']=='fusion_asso','commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='fusion_asso','commune_apres'] = df_hist['commune'].apply(lambda x:['Dunkerque – 59183'])
    # Changement arrondissement
    df_hist.loc[df_hist['type_modif']=='chgmt_arrond', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='chgmt_arrond', 'commune_apres']  = df_hist['commune']
    # Devient déléguée
    df_hist.loc[df_hist['type_modif']=='devient_deleg', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='devient_deleg', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Rétablissement
    df_hist.loc[df_hist['type_modif']=='retablissement', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='retablissement', 'commune_apres'] = df_hist['commune']
    # Reste déléguée
    df_hist.loc[df_hist['type_modif']=='reste_deleg', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='reste_deleg', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Reste non déléguée
    df_hist.loc[df_hist['type_modif']=='reste_non_deleg', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='reste_non_deleg', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Devient simple
    df_hist.loc[df_hist['type_modif']=='devient_simple', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='devient_simple', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(r"devient (?:d\'|l\')?([a-zA-ZÀ-ÖØ-öø-ÿ\-\' ]+)(?: +suite|\.)", x))
    # Transfert de chef lieu  - cas unique de L'Oudon	
    df_hist.loc[df_hist['type_modif']=='transfert_cheflieu', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='transfert_cheflieu', 'commune_apres'] = df_hist['commune'].apply(lambda x: ["L'Oudon (14472)"])
    # Devient commune nouvelle
    df_hist.loc[df_hist['type_modif']=='devient_comm_nouv', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='devient_comm_nouv', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(r"(?:d\'|l\')?((?:L[ae] |Les |Haut |du )?[a-zA-ZÀ-ÖØ-öø-ÿ\-\']+ \([0-9]+\)) \(commune nouvelle\)", x))
    # On supprime la ligne car le détail ne donne pas le code commune + une ligne est créée pour la création de la nouvelle commune
    # Devient fusion simple  - cas unique de Saint-Germain-Source-Seine devenant Source-Seine
    df_hist.loc[df_hist['type_modif']=='devient_fusion_simple', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='devient_fusion_simple', 'commune_apres'] = df_hist['commune'].apply(lambda x:['Source-Seine (21084)'])
    # Suppression
    df_hist.loc[df_hist['type_modif']=='suppression', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='suppression', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Changement canton
    df_hist.loc[df_hist['type_modif']=='chgmt_canton', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='chgmt_canton', 'commune_apres'] = df_hist['commune']
    # Rattachement simple
    df_hist.loc[df_hist['type_modif']=='rattache_simple', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='rattache_simple', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Rattachement fusion
    df_hist.loc[df_hist['type_modif']=='rattache_fusion', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='rattache_fusion', 'commune_apres'] = df_hist['detail'].apply(lambda x: re.findall(pattern, x))
    # Fusion simple
    df_hist.loc[df_hist['type_modif']=='fusion_simple', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='fusion_simple', 'commune_apres'] = df_hist['commune']
    # Separation
    df_hist.loc[df_hist['type_modif']=='separation', 'commune_avant'] = df_hist['commune']
    df_hist.loc[df_hist['type_modif']=='separation', 'commune_apres'] = df_hist['commune']

    return df_hist

def unpivot_ls_communes(df_hist):
    """Dépivote le DataFrame sur les listes de communes avant et après 

   Args:
        df_hist (DataFrame): le DataFrame contenant les listes de communes avant et après 
    
    Returns:
        df_hist (DataFrame): le DataFrame contenant chacune dans chaque ligne une unique commune avant et après
    """
    df_hist2 = pd.DataFrame()
    for start_index, row in df_hist.iterrows():
        row_cible = {'date_deffet': [row['date_deffet']],
                    'commune': [row['commune']],
                    'c_av': [row['commune_avant']],
                    'c_ap': [row['commune_apres']],
                    'type_modif': [row['type_modif']],
                    'commune_avant': np.nan,
                    'cc_avant': np.nan,
                    'commune_apres': np.nan,
                    'cc_apres': np.nan,
                    'detail': [row['detail']]
                    }
        if isinstance(row['commune_avant'],list):
            for com_av_el in row['commune_avant']:
                row_cible = fill_row(row_cible, com_av_el, row['commune_apres'])
                df_hist2 = pd.concat([df_hist2, pd.DataFrame(pd.DataFrame(row_cible))], ignore_index=True)  
        elif isinstance(row['commune_apres'],list):
            for com_ap_el in row['commune_apres']:
                row_cible = fill_row(row_cible, row['commune_avant'], com_ap_el)
                df_hist2 = pd.concat([df_hist2, pd.DataFrame(pd.DataFrame(row_cible))], ignore_index=True)
        else:
            row_cible = fill_row(row_cible, row['commune_avant'], row['commune_apres'])
            df_hist2 = pd.concat([df_hist2, pd.DataFrame(pd.DataFrame(row_cible))], ignore_index=True)
    df_hist2['cc_apres'] = df_hist2['cc_apres'].fillna(df_hist2['cc_avant'])
    
    df_hist3 = df_hist2[['date_deffet', 'commune_avant', 'cc_avant', 'commune_apres', 'cc_apres', 'detail']]
    # df_hist3 = df_hist3.assign(commune_avant=lambda x: ['LE '+y[3:] if (isinstance(y,str)=='True') & (y.upper()[:3] == 'DU ') else y for y in x['commune_avant']],
    #                            commune_apres=lambda x: ['LE '+y[3:] if (isinstance(y,str)=='True') & (y.upper()[:3] == 'DU ') else y for y in x['commune_apres']])
    
    df_hist3 = df_hist3.assign(commune_apres_length = lambda x: x['commune_apres'].str.len())
    idx = df_hist3.groupby(['date_deffet', 'cc_avant','cc_apres'])['commune_apres_length'].idxmax()
    df_hist3 = df_hist3.loc[idx].reset_index(drop=True)
    df_hist3 = df_hist3[['date_deffet', 'commune_avant', 'cc_avant', 'commune_apres', 'cc_apres', 'detail']]
    df_hist3 = df_hist3.assign(commune_avant= lambda x: normalise_name(x['commune_avant']),
                               commune_apres= lambda x: normalise_name(x['commune_apres']))
    return df_hist3[~((df_hist3['commune_avant'] == df_hist3['commune_apres']) & (df_hist3['cc_avant'] == df_hist3['cc_apres']))][['date_deffet','commune_avant','cc_avant','commune_apres','cc_apres']]
