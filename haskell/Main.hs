module Main (main) where

import qualified Data.ByteString.Lazy as BL
import System.Environment (getArgs)
import System.Exit (ExitCode (..), exitWith)
import System.IO (hPutStrLn, stderr)

import Validator

main :: IO ()
main = do
  args <- getArgs
  case args of
    [input] -> run input Nothing
    [input, output] -> run input (Just output)
    _ -> failWith "usage: validator trades.csv [violations.csv]"

run :: FilePath -> Maybe FilePath -> IO ()
run input output = do
  contents <- BL.readFile input
  case decodeTrades contents of
    Left problem -> failWith ("csv parse error: " ++ problem)
    Right trades -> do
      let report = validateTrades defaultRiskConfig trades
          found = violations report
      mapM_ (\path -> BL.writeFile path (encodeViolations found)) output
      putStrLn ("trades checked: " ++ show (totalTrades report))
      putStrLn ("valid:          " ++ show (validTrades report))
      putStrLn ("rejected:       " ++ show (rejectedTrades report))
      putStrLn ("final cash:     " ++ show (cash (finalPortfolio report)))
      mapM_ (\(number, problem) -> putStrLn ("  trade " ++ show number ++ ": " ++ problem)) found
      if null found then pure () else exitWith (ExitFailure 1)

failWith :: String -> IO a
failWith message = do
  hPutStrLn stderr message
  exitWith (ExitFailure 2)
