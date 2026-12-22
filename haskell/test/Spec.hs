{-# LANGUAGE OverloadedStrings #-}

module Main (main) where

import Control.Monad (unless)
import System.Exit (exitFailure)

import Validator

buy, sell :: Trade
buy = Trade 1 "AAPL" Nothing "2025-01-01T10:00:00" 100 10 "BUY" Nothing
sell = buy { tradeId = 2, timestamp = "2025-01-01T11:00:00", side = "SELL" }

problems :: [Trade] -> [String]
problems = map snd . violations . validateTrades defaultRiskConfig

rejects :: String -> [Trade] -> Bool
rejects expected trades = problems trades == [expected]

checks :: [(String, Bool)]
checks =
  [ ("accepts a buy and a sell", null (problems [buy, sell]))
  , ("accepts fractional seconds", null (problems [buy { timestamp = "2025-01-01T10:00:00.404423" }]))
  , ("rejects a bad timestamp", rejects "invalid timestamp" [buy { timestamp = "yesterday" }])
  , ("rejects a zero price", rejects "invalid price" [buy { price = 0 }])
  , ("rejects a price that is not a number", rejects "invalid price" [buy { price = 0 / 0 }])
  , ("rejects a zero quantity", rejects "invalid quantity" [buy { quantity = 0 }])
  , ("rejects an unknown side", rejects "invalid side" [buy { side = "HOLD" }])
  , ("rejects a negative fee", rejects "invalid fee" [buy { fee = Just (-1) }])
  , ("rejects a sell without a position", rejects "insufficient position for sell" [sell])
  , ("rejects a position over the limit", rejects "position size too large" [buy { quantity = 51 }])
  , ("counts the held position towards the limit",
      rejects "position size too large" [buy { quantity = 30 }, buy { tradeId = 2, quantity = 30 }])
  , ("lets a grown position be sold",
      null (problems [buy { quantity = 50 }, sell { quantity = 50, price = 200 }]))
  , ("rejects a buy that fees push past available cash",
      rejects "insufficient cash for buy"
        [ buy { quantity = 50 }, buy { tradeId = 2, symbol = "MSFT", quantity = 50, fee = Just 1 } ])
  , ("rejects a fill at its signal time",
      rejects "lookahead: trade is not after its signal" [buy { signalTimestamp = Just (timestamp buy) }])
  , ("accepts fractional quantities that add up exactly",
      null (problems
        [ buy { quantity = 0.1 }
        , buy { tradeId = 2, quantity = 0.2 }
        , sell { tradeId = 3, quantity = 0.3 } ]))
  , ("reads a small quantity in exponent form",
      fmap (map quantity) (decodeTrades "id,symbol,timestamp,price,quantity,side\n1,BTC-USD,2025-01-01T10:00:00,100,1e-06,BUY\n")
        == Right [0.000001])
  , ("rejects trades out of order",
      rejects "trade out of time order" [buy, sell { timestamp = "2025-01-01T09:00:00" }])
  , ("remembers the time of a rejected trade",
      problems [buy { price = 0 }, sell { timestamp = "2025-01-01T09:00:00", side = "BUY" }]
        == ["invalid price", "trade out of time order"])
  , ("rejects a trade value that overflows",
      rejects "invalid trade value" [buy { price = 1.0e308 }])
  , ("rejects a sell whose fee cannot be paid",
      rejects "insufficient cash for sell fee" [buy, sell { fee = Just 10001 }])
  , ("charges fees to cash",
      cash (finalPortfolio (validateTrades defaultRiskConfig [buy { fee = Just 5 }])) == 8995)
  , ("counts a trade with several problems once",
      let report = validateTrades defaultRiskConfig [buy { price = 0, quantity = 0 }]
      in rejectedTrades report == 1 && validTrades report == 0 && length (violations report) == 2)
  , ("reads the original csv columns",
      decodeTrades "id,symbol,timestamp,price,quantity,side\n1,AAPL,2025-01-01T10:00:00,100,10,BUY\n"
        == Right [buy])
  , ("reads the optional csv columns",
      decodeTrades "id,symbol,signal_timestamp,timestamp,price,quantity,side,fee\n1,AAPL,2025-01-01T09:00:00,2025-01-01T10:00:00,100,10,BUY,1.5\n"
        == Right [buy { signalTimestamp = Just "2025-01-01T09:00:00", fee = Just 1.5 }])
  ]

main :: IO ()
main = do
  let failed = [name | (name, passed) <- checks, not passed]
  mapM_ (putStrLn . ("failed: " ++)) failed
  putStrLn (show (length checks - length failed) ++ " of " ++ show (length checks) ++ " checks passed")
  unless (null failed) exitFailure
