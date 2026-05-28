import pandas as pd
import os, sys
import xml.etree.ElementTree as ET


def is_cplex_xml_solution(results_file):
    with open(results_file, 'rb') as f:
        start = f.read(200).lstrip()
    return start.startswith(b'<?xml') or start.startswith(b'<CPLEXSolution')


def read_cplex_solution(results_file):
    records = []

    for _, elem in ET.iterparse(results_file, events=('end',)):
        if elem.tag != 'variable':
            continue

        name = elem.attrib.get('name', '')
        if '(' not in name or not name.endswith(')'):
            elem.clear()
            continue

        parameter, id_value = name.split('(', 1)
        id_value = id_value[:-1]
        records.append({
            'value': elem.attrib.get('value', '0'),
            'parameter': parameter,
            'id': id_value,
        })
        elem.clear()

    df = pd.DataFrame(records, columns=['value', 'parameter', 'id'])
    if df.empty:
        raise ValueError('No variables were found in the CPLEX solution file.')
    df['value'] = df['value'].astype(float).round(4)
    return df


def read_cbc_solution(results_file):
    df = pd.read_csv(results_file, sep='\t')

    df.columns = ['temp']
    df['temp'] = df['temp'].str.lstrip(' *\n\t')
    df[['temp','value']] = df['temp'].str.split(')', expand=True)
    df = df.applymap(lambda x: x.strip() if isinstance(x,str) else x)
    df['value'] = df['value'].str.split(' ', expand=True)[0]
    df[['parameter','id']] = df['temp'].str.split('(', expand=True)
    df['parameter'] = df['parameter'].str.split(' ', expand=True)[1]
    df = df.drop('temp', axis=1)
    df['value'] = df['value'].astype(float).round(4)
    return df


def read_solution(results_file):
    if is_cplex_xml_solution(results_file):
        return read_cplex_solution(results_file)
    return read_cbc_solution(results_file)


def generate_csv_files(data_file, results_file, base_folder=os.getcwd(), output_folder='csv'):

    pd.set_option('mode.chained_assignment', None)

    lines = []

    parsing = False
    parsing_year = False
    parsing_tech = False
    parsing_fuel = False
    parsing_mode = False
    parsing_storage = False
    parsing_emission = False

    otoole = False

    year_list = []
    fuel_list = []
    tech_list = []
    storage_list = []
    mode_list = []
    emission_list = []

    data_all = []
    data_out = []
    data_inp = []
    output_table = []
    input_table = []
    storage_to = []
    storage_from = []
    emission_table = []
    
    params_to_check = ['OutputActivityRatio', 
                       'InputActivityRatio', 
                       'TechnologyToStorage', 
                       'TechnologyFromStorage', 
                       'EmissionActivityRatio']

    with open(data_file, 'r') as f:
        for line in f:
            line = line.rstrip().replace('\t', ' ')
            if line.startswith('# Model file written by *otoole*'):
                otoole = True
            if parsing_year:
                year_list += [line.strip()] if line.strip() not in ['', ';'] else []
            if parsing_fuel:
                fuel_list += [line.strip()] if line.strip() not in ['', ';'] else []
            if parsing_tech:
                tech_list += [line.strip()] if line.strip() not in ['', ';'] else []
            if parsing_storage:
                storage_list += [line.strip()] if line.strip() not in ['', ';'] else []
            if parsing_mode:
                mode_list += [line.strip()] if line.strip() not in ['', ';'] else []
            if parsing_emission:
                emission_list += [line.strip()] if line.strip() not in ['', ';'] else []
                
            if line.startswith('set YEAR'):
                if len(line.split('=')[1]) > 1:                    
                    year_list = line.split(' ')[3:-1]
                else:
                    parsing_year = True
            if line.startswith('set COMMODITY'): # Extracts list of COMMODITIES from data file. Some models use FUEL instead.
                if len(line.split('=')[1]) > 1:
                    fuel_list = line.split(' ')[3:-1]
                else:
                    parsing_fuel = True
            if line.startswith('set FUEL'): # Extracts list of FUELS from data file. Some models use COMMODITIES instead.
                if len(line.split('=')[1]) > 1:
                    fuel_list = line.split(' ')[3:-1]
                else:
                    parsing_fuel = True
            if line.startswith('set TECHNOLOGY'):
                if len(line.split('=')[1]) > 1:
                    tech_list = line.split(' ')[3:-1]
                else:
                    parsing_tech = True
            if line.startswith('set STORAGE'):
                if len(line.split('=')[1]) > 1:
                    storage_list = line.split(' ')[3:-1]
                else:
                    parsing_storage = True
            if line.startswith('set MODE_OF_OPERATION'):
                if len(line.split('=')[1]) > 1:
                    mode_list = line.split(' ')[3:-1]
                else:
                    parsing_mode = True
            if line.startswith('set EMISSION'):
                if len(line.split('=')[1]) > 1:
                    emission_list = line.split(' ')[3:-1]
                else:
                    parsing_emission = True

            if line.startswith(";"):
                parsing_year = False
                parsing_tech = False
                parsing_fuel = False
                parsing_mode = False
                parsing_storage = False
                parsing_emission = False

    start_year = year_list[0]

    if not otoole:
        with open(data_file, 'r') as f:
            for line in f:
                line = line.rstrip().replace('\t', ' ')
                if line.startswith(";"):
                    parsing = False

                if parsing:
                    if line.startswith('['):
                        fuel = line.split(',')[2]
                        tech = line.split(',')[1]
                    elif line.startswith(start_year):
                        years = line.rstrip(':= ;\n').split(' ')[0:]
                        years = [i.strip(':=') for i in years]
                    else:
                        values = line.rstrip().split(' ')[1:]
                        mode = line.split(' ')[0]

                        if param_current =='OutputActivityRatio':
                            data_out.append(tuple([fuel, tech, mode]))
                            data_all.append(tuple([tech, mode]))
                            for i in range(0,len(years)):
                                output_table.append(tuple([tech, fuel, mode, years[i], values[i]]))

                        if param_current =='InputActivityRatio':
                            data_inp.append(tuple([fuel, tech, mode]))
                            data_all.append(tuple([tech, mode]))
                            for i in range(0,len(years)):
                                input_table.append(tuple([tech, fuel, mode, years[i], values[i]]))

                        if param_current == 'TechnologyToStorage' or param_current == 'TechnologyFromStorage':
                            if not line.startswith(mode_list[0]):
                                storage = line.split(' ')[0]
                                values = line.rstrip().split(' ')[1:]
                                for i in range(0, len(mode_list)):
                                    if values[i] != '0':
                                        if param_current == 'TechnologyToStorage':
                                            storage_to.append(tuple([storage, tech, mode_list[i]]))
                                            data_all.append(tuple([tech, mode_list[i]]))
                                        if param_current == 'TechnologyFromStorage':
                                            storage_from.append(tuple([storage, tech, mode_list[i]]))
                                            data_all.append(tuple([tech, mode_list[i]]))

                if line.startswith(('param OutputActivityRatio',
                                    'param InputActivityRatio',
                                    'param TechnologyToStorage',
                                    'param TechnologyFromStorage')):
                    param_current = line.split(' ')[1]
                    parsing = True

    if otoole:
        with open(data_file, 'r') as f:
            for line in f:
                details = line.split(' ')
                if line.startswith(";"):
                    parsing = False
                if parsing:
                    if len(details) > 1:
                        if param_current == 'OutputActivityRatio':
                            tech = details[1].strip()
                            fuel = details[2].strip()
                            mode = details[3].strip()
                            year = details[4].strip()
                            value = details[5].strip()

                            if float(value) != 0.0:
                                data_out.append(tuple([fuel, tech, mode]))
                                output_table.append(tuple([tech, fuel, mode, year, value]))
                                data_all.append(tuple([tech, mode]))

                        if param_current == 'InputActivityRatio':
                            tech = details[1].strip()
                            fuel = details[2].strip()
                            mode = details[3].strip()
                            year = details[4].strip()
                            value = details[5].strip()
                            if float(value) != 0.0:
                                data_inp.append(tuple([fuel, tech, mode]))
                                input_table.append(tuple([tech, fuel, mode, year, value]))
                                data_all.append(tuple([tech, mode]))

                        if param_current == 'TechnologyToStorage':
                            tech = details[1].strip()
                            storage = details[2].strip()
                            mode = details[3].strip()
                            value = details[4].strip()
                            if float(value) > 0.0:
                                storage_to.append(tuple([storage, tech, mode]))
                                data_all.append(tuple([storage, mode]))

                        if param_current == 'TechnologyFromStorage':
                            tech = details[1].strip()
                            storage = details[2].strip()
                            mode = details[3].strip()
                            value = details[4].strip()
                            if float(value) > 0.0:
                                storage_from.append(tuple([storage, tech, mode]))
                                data_all.append(tuple([storage, mode]))

                        if param_current == 'EmissionActivityRatio':
                            tech = details[1].strip()
                            emission = details[2].strip()
                            mode = details[3].strip()
                            value = details[5].strip()
                            if float(value) != 0.0:
                                emission_table.append(tuple([emission, tech, mode]))
                                data_all.append(tuple([tech, mode]))

                if any(param in line for param in params_to_check):
                    param_current = details[-2]
                    parsing = True

    output_path = os.path.join(base_folder, output_folder)
    os.makedirs(output_path, exist_ok=True)

    df = read_solution(results_file)

    params = df.parameter.unique()
    all_params = {}
    cols = {'NewCapacity':['r','t','y'],
            'AccumulatedNewCapacity':['r','t','y'],
            'TotalCapacityAnnual':['r','t','y'],
            'CapitalInvestment':['r','t','y'],
            'AnnualVariableOperatingCost':['r','t','y'],
            'AnnualFixedOperatingCost':['r','t','y'],
            'SalvageValue':['r','t','y'],
            'DiscountedSalvageValue':['r','t','y'],
            'TotalTechnologyAnnualActivity':['r','t','y'],
            'RateOfActivity':['r','l','t','m','y'],
            'RateOfTotalActivity':['r','t','l','y'],
            'Demand':['r','l','f','y'],
            'TotalAnnualTechnologyActivityByMode':['r','t','m','y'],
            'TotalTechnologyModelPeriodActivity':['r','t'],
            'ProductionByTechnology':['r','l','t','f','y'],
            'ProductionByTechnologyAnnual':['r','t','f','y'],
            'AnnualTechnologyEmissionByMode':['r','t','e','m','y'],
            'AnnualTechnologyEmission':['r','t','e','y'],
            'AnnualEmissions':['r','e','y'],
            'DiscountedTechnologyEmissionsPenalty':['r','t','y'],
            'RateOfProductionByTechnology':['r','l','t','f','y'],
            'RateOfUseByTechnology':['r','l','t','f','y'],
            'UseByTechnology':['r','l','t','f','y'],
            'RateOfProductionByTechnologyByMode':['r','l','t','f','m','y'],
            'RateOfUseByTechnologyByMode':['r','l','t','f','m','y'],
            'TechnologyActivityChangeByMode':['r','t','m','y'],
            'TechnologyActivityChangeByModeCostTotal':['r','t','m','y'],
            'InputToNewCapacity':['r','t','f','y'],
            'InputToTotalCapacity':['r','t','f','y'],
            'DiscountedCapitalInvestment':['r','t','y'],
            'DiscountedOperatingCost':['r','t','y'],
            'TotalDiscountedCostByTechnology':['r','t','y'],
            'NumberOfNewTechnologyUnits':['r','t','y'],
            'NewStorageCapacity':['r','s','y'],
            'SalvageValueStorage':['r','s','y'],
            'StorageLevelYearStart':['r','s','y'],
            'StorageLevelYearFinish':['r','s','y'],
            'StorageLevelSeasonStart':['r','s','ls','y'],
            'StorageLevelDayTypeStart':['r','s','ls','ld','y'],
            'StorageLevelDayTypeFinish':['r','s','ls','ld','y'],
            'DiscountedSalvageValueStorage':['r','s','y'],
            'Charging':['r','s','f','l','y'],
            'Discharging':['r','s','f','l','y'],
            'RateOfNetStorageActivity':['r','s','ls','ld','lh','y'],
            'NetChargeWithinYear':['r','s','ls','ld','lh','y'],
            'NetChargeWithinDay':['r','s','ls','ld','lh','y'],
            'StorageLowerLimit':['r','s','y'],
            'StorageUpperLimit':['r','s','y'],
            'AccumulatedNewStorageCapacity':['r','s','y'],
            'CapitalInvestmentStorage':['r','s','y'],
            'DiscountedCapitalInvestmentStorage':['r','s','y'],
            'DiscountedSalvageValueStorage':['r','s','y'],
            'TotalDiscountedStorageCost':['r','s','y'],
            'RateOfNetStorageActivity':['r','s','ls','ld','lh','y'],
            }

    for each in params:
        if each not in cols:
            continue
        df_p = df[df.parameter == each]
        df_p[cols[each]] = df_p['id'].str.split(',',expand=True)
        result_columns = cols[each] + ['value']
        df_p = df_p[result_columns] # Reorder dataframe to include 'value' as last column
        all_params[each] = pd.DataFrame(df_p) # Create a dataframe for each parameter
        df_p = df_p.rename(columns={'value':each})
        df_p.to_csv(os.path.join(output_path, str(each) + '.csv'), index=None) # Print data for each parameter to a CSV file

    year_split = []
    parsing = False

    with open(data_file, 'r') as f:
        for line in f:
            line = line.rstrip().replace('\t', ' ')
            if line.startswith(";"):
                parsing = False
            if parsing:
                if line.startswith(start_year):
                    years = line.rstrip().split(' ')[0:]
                    years = [i.strip(':=') for i in years]
                    years = list(filter(None, years))
                elif not line.startswith(start_year):
                    time_slice = line.rstrip().split(' ')[0]
                    values = line.rstrip().split(' ')[1:]
                    for i in range(0,len(years)):
                        year_split.append(tuple([time_slice,years[i],values[i]]))
            if line.startswith('param YearSplit'):
                parsing = True

    df_yearsplit = pd.DataFrame(year_split, columns=['l','y','YearSplit'])
    df_activity = all_params['RateOfActivity'].rename(columns={'value':'RateOfActivity'})

    df_output = pd.DataFrame(output_table, columns=['t','f','m','y','OutputActivityRatio'])
    df_out_ys = pd.merge(df_output, df_yearsplit, on='y')
    df_out_ys['OutputActivityRatio'] = df_out_ys['OutputActivityRatio'].astype(float)
    df_out_ys['YearSplit'] = df_out_ys['YearSplit'].astype(float)

    df_prod = pd.merge(df_out_ys, df_activity, on=['t','m','l','y'])
    df_prod['ProductionByTechnologyAnnual'] = df_prod['OutputActivityRatio']*df_prod['YearSplit']*df_prod['RateOfActivity']
    df_prod = df_prod.drop(['OutputActivityRatio','YearSplit','RateOfActivity'], axis=1)
    df_prod = df_prod.groupby(['r','t','f','y'])['ProductionByTechnologyAnnual'].sum().reset_index()
    df_prod['ProductionByTechnologyAnnual'] = df_prod['ProductionByTechnologyAnnual'].astype(float).round(4)
    df_prod.to_csv(os.path.join(output_path, 'ProductionByTechnologyAnnual.csv'), index=None)
    all_params['ProductionByTechnologyAnnual'] = df_prod.rename(columns={'ProductionByTechnologyAnnual':'value'})


    df_input = pd.DataFrame(input_table, columns=['t','f','m','y','InputActivityRatio'])
    df_in_ys = pd.merge(df_input, df_yearsplit, on='y')
    df_in_ys['InputActivityRatio'] = df_in_ys['InputActivityRatio'].astype(float)
    df_in_ys['YearSplit'] = df_in_ys['YearSplit'].astype(float)

    df_use = pd.merge(df_in_ys, df_activity, on=['t','m','l','y'])
    df_use['UseByTechnologyAnnual'] = df_use['InputActivityRatio']*df_use['YearSplit']*df_use['RateOfActivity']
    df_use = df_use.drop(['InputActivityRatio','YearSplit','RateOfActivity'], axis=1)
    df_use = df_use.groupby(['r','t','f','y'])['UseByTechnologyAnnual'].sum().reset_index()
    df_use['UseByTechnologyAnnual'] = df_use['UseByTechnologyAnnual'].astype(float).round(4)
    df_use.to_csv(os.path.join(output_path, 'UseByTechnologyAnnual.csv'), index=None)
    all_params['UseByTechnologyAnnual'] = df_use.rename(columns={'UseByTechnologyAnnual':'value'})

if __name__ == '__main__':

    if len(sys.argv) not in [1, 3, 4]:
        msg = "Usage: python {} [<datafile> <resultsfile> [output_folder]]"
        print(msg.format(sys.argv[0]))
        sys.exit(1)
    elif len(sys.argv) == 1:
        data_file = 'data.txt'
        results_file = 'results.sol'
        generate_csv_files(data_file, results_file)
    else:
        data_file = sys.argv[1]
        results_file = sys.argv[2]
        output_folder = sys.argv[3] if len(sys.argv) == 4 else 'csv'
        generate_csv_files(data_file, results_file, output_folder=output_folder)
