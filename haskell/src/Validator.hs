{-# LANGUAGE OverloadedStrings #-}

module Validator
  ( Trade (..)
  , Portfolio (..)
  , RiskConfig (..)
  , Report (..)
  , Violation
  , decodeTrades
  , defaultRiskConfig
  , encodeViolations
  , validTrades
  , validateTrades
  ) where

import qualified Data.ByteString.Lazy as BL
import qualified Data.Csv as Csv
import Data.List (foldl')
import qualified Data.HashMap.Strict as HashMap
import qualified Data.Map.Strict as Map
import Data.Maybe (fromMaybe, isNothing)
import Data.Scientific (Scientific, toRealFloat)
import Data.Time (LocalTime, defaultTimeLocale, parseTimeM)
import qualified Data.Vector as V

data Trade = Trade
  { tradeId         :: !Int
  , symbol          :: !String
  , signalTimestamp :: !(Maybe String)
  , timestamp       :: !String
  , price           :: !Double
  , quantity        :: !Scientific
  , side            :: !String
  , fee             :: !(Maybe Double)
  } deriving (Eq, Show)

data Portfolio = Portfolio
  { cash      :: !Double
  , positions :: !(Map.Map String Scientific)
  } deriving (Eq, Show)

data RiskConfig = RiskConfig
  { maxPositionValue :: !Double
  , initialCapital   :: !Double
  } deriving (Eq, Show)

type Violation = (Int, String)

data Report = Report
  { totalTrades    :: !Int
  , rejectedTrades :: !Int
  , violations     :: ![Violation]
  , finalPortfolio :: !Portfolio
  } deriving (Eq, Show)

data Progress = Progress
  { current      :: !Portfolio
  , lastTime     :: !(Maybe LocalTime)
  , rejections   :: ![(Int, [String])]
  }

instance Csv.FromNamedRecord Trade where
  parseNamedRecord r =
    Trade <$> r Csv..: "id"
          <*> r Csv..: "symbol"
          <*> optional "signal_timestamp"
          <*> r Csv..: "timestamp"
          <*> r Csv..: "price"
          <*> r Csv..: "quantity"
          <*> r Csv..: "side"
          <*> optional "fee"
    where
      optional name = maybe (pure Nothing) Csv.parseField (HashMap.lookup name r)

defaultRiskConfig :: RiskConfig
defaultRiskConfig = RiskConfig
  { maxPositionValue = 5000
  , initialCapital = 10000
  }

decodeTrades :: BL.ByteString -> Either String [Trade]
decodeTrades = fmap (V.toList . snd) . Csv.decodeByName

encodeViolations :: [Violation] -> BL.ByteString
encodeViolations found =
  Csv.encode [("trade_id" :: String, "problem" :: String)]
    <> Csv.encode found

validTrades :: Report -> Int
validTrades report = totalTrades report - rejectedTrades report

validateTrades :: RiskConfig -> [Trade] -> Report
validateTrades config trades = Report
  { totalTrades = length trades
  , rejectedTrades = length rejected
  , violations = [(number, problem) | (number, problems) <- rejected, problem <- problems]
  , finalPortfolio = current final
  }
  where
    start = Progress (Portfolio (initialCapital config) Map.empty) Nothing []
    final = foldl' (step config) start trades
    rejected = reverse (rejections final)

step :: RiskConfig -> Progress -> Trade -> Progress
step config progress trade
  | null problems = advanced { current = applyTrade trade (current progress) }
  | otherwise = advanced
      { rejections = (tradeId trade, problems) : rejections progress }
  where
    advanced = progress
      { lastTime = max (lastTime progress) (parseTimestamp (timestamp trade)) }
    fieldProblems = checkFields trade
    problems
      | null fieldProblems =
          checkTiming (lastTime progress) trade ++ checkRisk config (current progress) trade
      | otherwise = fieldProblems

checkFields :: Trade -> [String]
checkFields trade = concat
  [ [ "invalid price" | not (isFinite (price trade)) || price trade <= 0 ]
  , [ "invalid quantity" | quantity trade <= 0 ]
  , [ "invalid trade value" | isFinite (price trade), not (isFinite (tradeValue trade)) ]
  , [ "invalid side" | side trade `notElem` ["BUY", "SELL"] ]
  , [ "invalid fee" | not (isFinite (tradeFee trade)) || tradeFee trade < 0 ]
  , [ "invalid timestamp" | isNothing (parseTimestamp (timestamp trade)) ]
  , [ "invalid signal timestamp"
    | Just value <- [signalTimestamp trade], isNothing (parseTimestamp value) ]
  ]

checkTiming :: Maybe LocalTime -> Trade -> [String]
checkTiming previous trade = concat
  [ [ "trade out of time order" | Just earlier <- [previous], executed < Just earlier ]
  , [ "lookahead: trade is not after its signal"
    | Just value <- [signalTimestamp trade], executed <= parseTimestamp value ]
  ]
  where
    executed = parseTimestamp (timestamp trade)

checkRisk :: RiskConfig -> Portfolio -> Trade -> [String]
checkRisk config portfolio trade
  | side trade == "BUY" = concat
      [ [ "position size too large"
        | toRealFloat (held + quantity trade) * price trade > maxPositionValue config ]
      , [ "insufficient cash for buy"
        | tradeValue trade + tradeFee trade > cash portfolio ]
      ]
  | otherwise = concat
      [ [ "insufficient position for sell" | held < quantity trade ]
      , [ "insufficient cash for sell fee"
        | tradeFee trade > cash portfolio + tradeValue trade ]
      ]
  where
    held = Map.findWithDefault 0 (symbol trade) (positions portfolio)

applyTrade :: Trade -> Portfolio -> Portfolio
applyTrade trade portfolio = Portfolio
  { cash = cash portfolio - toRealFloat change * price trade - tradeFee trade
  , positions = Map.filter (/= 0)
      (Map.insertWith (+) (symbol trade) change (positions portfolio))
  }
  where
    change = if side trade == "BUY" then quantity trade else negate (quantity trade)

tradeValue :: Trade -> Double
tradeValue trade = toRealFloat (quantity trade) * price trade

tradeFee :: Trade -> Double
tradeFee = fromMaybe 0 . fee

isFinite :: Double -> Bool
isFinite value = not (isNaN value || isInfinite value)

parseTimestamp :: String -> Maybe LocalTime
parseTimestamp = parseTimeM False defaultTimeLocale "%Y-%m-%dT%H:%M:%S%Q"
