# Set 1: example phrasings (builds the classifiers)

These examples teach the classifiers what each intent looks like. The rule-based
classifier's keywords are written from them, and the embedding classifier embeds them.
Rewordings are fine here. The test set (set 2) must be worded differently and is never
used to build or tune anything.

Format: one `## intent_name` heading per intent, one example per `-` line.

## driver_performance

- How many points and wins did Hamilton get in 2020?
- How many career podiums does Leclerc have?
- What's Verstappen's average finish at Monza?
- How many wins did Alonso have at Silverstone before 2015?
- How did Norris do in the 2023 season?
- What was Sainz's points total in 2021?
- How many times has Russell finished in the top 3?
- Tell me Bottas's results at Monaco.
- Where does Pérez usually finish at Baku?
- How many Grand Prix victories does Vettel have?

- What is Leclerc's record at Monaco?
- How many points did Russell score last year?
- Count Räikkönen's wins in 2007.
- What's Ricciardo's best finish in 2021?
- How consistent was Bottas in 2019?
- Show me Ocon's wins.
- How many podium finishes did Alonso have in 2023?
- What was Stroll's average finishing position in 2022?
- How well did Tsunoda perform at Suzuka?
- How many Grand Prix has Hülkenberg started in his career?

## constructor_performance

- How many points did Ferrari score in 2022?
- How reliable was Williams between 2014 and 2021?
- How many wins has McLaren had in its history?
- How many podiums did Red Bull get at Silverstone?
- How did Mercedes do in 2019?
- What was Alpine's points total in 2023?
- How often did Haas cars finish races between 2016 and 2020?
- How many Grand Prix victories does Williams have?
- How many top 3 finishes did Aston Martin get in 2023?
- How good was redbull at Monza over the years?

- How many races did Mercedes win in 2016?
- How many points did Red Bull rack up in 2021?
- How many one-two finishes did Ferrari get in 2004?
- What's McLaren's record at Monza?
- How many podiums has Sauber had?
- How competitive was Alpine in 2022?
- How successful has Lotus been at Monaco?
- What was Toro Rosso's points haul in 2019?
- How reliable has Haas been since 2016?
- What was Williams's best season?

## head_to_head

- Who finished ahead more often, Norris or Ricciardo at McLaren?
- Who out-qualified whom more often in 2022, Leclerc or Sainz?
- Who scored more points in 2021, Hamilton or Verstappen?
- Who got more podiums when Alonso and Hamilton were teammates at McLaren?
- Compare Russell and Hamilton in 2023.
- Was Pérez or Verstappen faster at Red Bull?
- Bottas vs Hamilton, who won more races?
- Who beat whom more often, Vettel or Leclerc at Ferrari?
- How does Norris stack up against Piastri?
- Which of Ocon and Gasly had the better 2023 season?

- Who came out on top between Vettel and Webber at Red Bull?
- Hamilton versus Rosberg in 2016: who scored more?
- Did Bottas ever beat Hamilton over a season?
- Who had more wins, Prost or Senna?
- Norris or Sainz: who finished higher more often in 2020?
- Who was stronger in qualifying, Verstappen or Pérez?
- Compare Alonso's and Räikkönen's results at Ferrari.
- How did Ocon do against Alonso at Alpine?
- Which teammate scored more podiums at Mercedes in 2014, Hamilton or Rosberg?
- Who outscored whom in 2019, Leclerc or Vettel?

## race_circuit_facts

- Who won the 2019 German Grand Prix?
- Who was on the podium at the 2021 Abu Dhabi Grand Prix?
- How many Grand Prix races have been held at Monza?
- Which country and city is Suzuka in?
- Who took the victory at Monaco in 2018?
- What were the top 3 at the 2022 Brazilian Grand Prix?
- Where is the Interlagos circuit?
- Which year was the first race at Silverstone?
- Give me the result of the 2020 Turkish Grand Prix.
- How many times has F1 raced in Bahrain?

- Who finished second at the 2021 Italian Grand Prix?
- Which driver won at Spa in 2022?
- What was the full result of the 2016 Monaco Grand Prix?
- In which country is the Red Bull Ring?
- When was the first Grand Prix at Suzuka?
- How many races has Zandvoort hosted?
- Who stood on the podium in Bahrain in 2023?
- What is the altitude of Interlagos?
- Who came third at the 2018 Chinese Grand Prix?
- Which circuits are in Italy?

## qualifying_grid

- How many pole positions did Hamilton get in 2019?
- Who started on pole at the 2021 British Grand Prix?
- Which driver gained the most places from the grid at Monza in 2021?
- How many times did Norris reach Q3 in 2023?
- Who qualified fastest at the 2022 Japanese Grand Prix?
- Where did Leclerc start the 2024 Monaco Grand Prix?
- What was Verstappen's qualifying position at Spa in 2023?
- How many poles does Vettel have?
- Who made up the most positions during the 2019 German Grand Prix?
- What was Russell's best lap time in qualifying at Silverstone 2022?

- Who secured pole position for the 2019 Brazilian Grand Prix?
- How many times did Leclerc start from first place in 2022?
- What grid position did Alonso start from in Bahrain in 2023?
- How many places did Pérez gain at the 2023 Miami Grand Prix?
- What was Hamilton's Q3 time at Silverstone in 2020?
- How often did Russell make it into Q3 in 2022?
- Who started last at the 2021 Brazilian Grand Prix?
- What was the starting order at the 2023 Monaco Grand Prix?
- Who qualified second at Spa in 2021?
- Which driver lost the most positions from the grid at the 2022 Bahrain Grand Prix?

## pit_stops

- What was the fastest pit stop at the 2023 Qatar Grand Prix?
- How many pit stops did Hamilton make at the 2021 British Grand Prix?
- What was the average number of stops per driver at the 2022 Monaco Grand Prix?
- Which driver had the fastest average pit stop in 2022?
- How long was Pérez's stop at the 2021 Brazilian Grand Prix?
- Who spent the least time in the pits at Monza in 2020?
- On which lap did Norris pit at the 2024 Miami Grand Prix?
- How many times did Leclerc stop in the 2023 Spanish Grand Prix?
- What was the slowest pit stop in 2019?
- Which drivers did a one-stop strategy at the 2022 Bahrain Grand Prix?

- What was the longest stop at the 2021 British Grand Prix?
- How many stops did each driver make at Monza in 2023?
- Which driver pitted the most at the 2022 Hungarian Grand Prix?
- When did Hamilton make his first stop in Abu Dhabi in 2021?
- What's the average pit stop time in 2023?
- Who had the slowest pit stop at Monaco in 2022?
- How many two-stop strategies were there at Silverstone in 2022?
- How long was Leclerc stationary during his stop at Zandvoort in 2023?
- Which pit stop was fastest in 2021?
- How many pit stops were made in total at the 2024 Singapore Grand Prix?

## season_history

- Who had the most points in the 2016 season?
- How many drivers raced in the 2005 season?
- How many races were in the 2024 season?
- Which team won the most races in the 2010 season?
- Who was the champion in 2008?
- How many different winners were there in 2012?
- Which team scored the most points in 2014?
- How many rounds did the 1990 season have?
- Who topped the standings in 2021?
- How many teams took part in 2019?

- Who won the championship in 2010?
- Which driver was world champion in 1988?
- Who won the constructors' championship in 2015?
- How many races did the 1950 season have?
- Who finished second in the 2021 championship?
- Which driver won the most races in 2023?
- How many different teams won a race in 2012?
- Who led the points table in 2005?
- How long was the calendar in 2020?
- How many drivers scored points in 2019?

## retirements

- How many times did Hamilton retire from a race in 2016?
- What was the most common reason for retiring in 2010?
- How many cars finished the 2011 Canadian Grand Prix?
- How many engine failures did Ferrari have in 2006?
- How many DNFs did Verstappen have in 2022?
- Why did Leclerc not finish the 2022 Spanish Grand Prix?
- How many drivers crashed out at the 2021 Hungarian Grand Prix?
- Which team had the most gearbox problems in 2015?
- How many retirements were there at the 2020 Austrian Grand Prix?
- How often did McLaren break down in 2017?

- How many races did Alonso not complete in 2015?
- Why did Hamilton retire at the 2016 Malaysian Grand Prix?
- How many mechanical failures did Red Bull suffer in 2022?
- How many DNFs were there in 2021?
- What was the most frequent cause of retirement in 1990?
- Who crashed at the 2020 Bahrain Grand Prix?
- Which driver had the most accidents in 2018?
- How many cars dropped out of the 2019 German Grand Prix?
- How many hydraulics problems did Mercedes have in 2014?
- How many cars were classified at the end of the 2023 Australian Grand Prix?

## out_of_scope

- What's the weather in Cairo today?
- Who won the 2023 Champions League?
- What tyres did Verstappen use at the 2021 Monaco Grand Prix?
- How much does Hamilton earn per year?
- Can you recommend a good pasta recipe?
- Who is the president of France?
- How many fans attended the 2023 British Grand Prix?
- What is Alonso's favourite food?
- How much does an F1 car cost?
- Explain how a car engine works.

- What's the best smartphone to buy?
- Who won the NBA finals in 2020?
- What is the capital of Japan?
- What helmet does Norris wear?
- How much fuel does an F1 car use per race?
- What music does Verstappen listen to?
- How many people watched the 2021 Abu Dhabi Grand Prix on TV?
- What is the ticket price for the Monaco Grand Prix?
- Tell me a joke.
- What was the weather during the 2021 Belgian Grand Prix?

## podium_prediction

- Predict Norris at the 2024 Miami Grand Prix.
- Will Leclerc get a podium at the 2024 Monaco Grand Prix if he starts on pole?
- What are Hamilton's chances of a top 3 at the 2023 British Grand Prix?
- Can Sainz finish on the podium in Singapore 2023 starting 5th?
- Is Russell likely to make the podium at Silverstone 2024?
- Predict whether Piastri finishes top 3 at the 2024 Italian Grand Prix.
- How likely is Pérez to finish on the podium at Baku 2023 from 3rd on the grid?
- Would Alonso get a podium at the 2023 Monaco Grand Prix?
- Give me the podium probability for Verstappen at the 2024 Dutch Grand Prix.
- Do you think Gasly can reach the top 3 at the 2023 Australian Grand Prix?

- Predict Leclerc at the 2024 Singapore Grand Prix.
- Will Verstappen reach the podium at the 2024 Brazilian Grand Prix?
- What are the odds of Hamilton getting a top 3 at Silverstone in 2024?
- Can Alonso make the podium at the 2023 Bahrain Grand Prix from 5th?
- Estimate Sainz's chance of a podium at the 2024 Mexico City Grand Prix.
- Is Norris going to finish top three at the 2024 Dutch Grand Prix?
- How likely is a podium for Ocon at Monaco in 2024?
- Run the podium model for Pérez at the 2023 Saudi Arabian Grand Prix.
- With a 3rd place grid slot, what is Leclerc's podium probability at the 2024 Hungarian Grand Prix?
- Should we expect Albon on the podium at the 2024 Canadian Grand Prix?

## driver_profile

- What nationality is Charles Leclerc?
- When was Fernando Alonso born?
- Which teams has Sebastian Vettel driven for?
- What is Lando Norris's car number and driver code?
- Where is Max Verstappen from?
- How old is Lewis Hamilton?
- What number does Oscar Piastri race with?
- Which country does Valtteri Bottas come from?
- What teams has Kimi Räikkönen been with?
- What's George Russell's three-letter code?
- What's Verstappen's birthday?
- Give me Russell's personal details.
- What's Sainz's full name?
- Is Norris British?
- What year was Michael Schumacher born?
- What's Albon's racing number?
- Who is Oscar Piastri?
- List every team Alonso has raced for.
- What abbreviation is used for Ricciardo?
- Where was Senna from?
